// Local one-shot review. Autodesk Revit 2027 Application.OpenIFCDocument.
// See docs/source/components/ui/revit406.py.md for API references and limits.
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Security.Cryptography;
using System.Text.Json;
using System.Text.RegularExpressions;
using Autodesk.Revit.Attributes;
using Autodesk.Revit.DB;
using Autodesk.Revit.UI;
using Autodesk.Revit.UI.Events;

namespace ThesisReview;

[Transaction(TransactionMode.Manual)]
public class ImportReview : IExternalApplication
{
    private ExternalEvent? review;
    private string folder = "";
    private string Local(string file) => Path.Combine(folder, file);
    private void Status(object result) =>
        File.WriteAllText(Local("status.json"), JsonSerializer.Serialize(result));

    public Result OnStartup(UIControlledApplication app)
    {
        string? selected = Environment.GetEnvironmentVariable("OPENSEES_REVIT406_SESSION");
        if (string.IsNullOrEmpty(selected)) return Result.Succeeded;
        folder = selected;
        try
        {
            if (!string.Equals(Path.GetDirectoryName(typeof(ImportReview).Assembly.Location),
                               folder, StringComparison.OrdinalIgnoreCase))
                return Result.Succeeded; // Never consume a different session’s request.
            review = ExternalEvent.Create(new ImportHandler(this));
            app.Idling += FirstIdle;
            Status(new { state = "WAITING_FOR_REVIT" });
            using (File.Create(Local("started.txt"))) { }
            return Result.Succeeded;
        }
        catch (Exception ex)
        {
            File.WriteAllText(Local("startup_error.txt"), ex.ToString());
            return Result.Failed;
        }
    }

    private void FirstIdle(object? sender, IdlingEventArgs args)
    {
        if (sender is not UIApplication app || review is null)
            return;
        app.Idling -= FirstIdle;
        var result = review.Raise();
        if (result != ExternalEventRequest.Accepted)
            Status(new { state = "EXTERNAL_EVENT_ERROR", detail = result.ToString() });
    }

    private sealed class ImportHandler(ImportReview owner) : IExternalEventHandler
    {
        public string GetName() => "OpenSees thesis IFC review";
        public void Execute(UIApplication app) => owner.Import(app);
    }

    // A Revit template can contain scope boxes and other model objects. Only
    // count a member as matched when its source IFC GUID survives the import.
    private int RecordMemberMap(Document document, string source, int expected)
    {
        var members = Regex.Matches(File.ReadAllText(source),
            @"(?m)^#\d+=IFC(?:BEAM|COLUMN|SLAB|PLATE|WALL|MEMBER|BUILDINGELEMENTPROXY)\('([^']+)',#\d+,'([^']+)',\$,'([^']+)',")
            .ToDictionary(m => m.Groups[1].Value,
                m => new { member = m.Groups[2].Value, group = m.Groups[3].Value });
        if (members.Count != expected) throw new InvalidDataException("Unexpected IFC member count.");
        var matches = new Dictionary<string, List<string>>();
        foreach (Element item in new FilteredElementCollector(document).WhereElementIsNotElementType())
        {
            if (item.Category?.CategoryType != CategoryType.Model) continue;
            string? guid = item.GetParameter(ParameterTypeId.IfcGuid)?.AsString();
            if (guid is null || !members.ContainsKey(guid) || item.get_BoundingBox(null) is null) continue;
            if (!matches.TryGetValue(guid, out var group))
                matches.Add(guid, group = new List<string>());
            group.Add(item.UniqueId);
        }
        var rows = members.Select(pair => new
        {
            ifcGuid = pair.Key, pair.Value.member, pair.Value.group,
            revitIds = matches.GetValueOrDefault(pair.Key) ?? new List<string>()
        });
        File.WriteAllText(Local("member-map.json"), JsonSerializer.Serialize(rows));
        return matches.Count(pair => pair.Value.Count == 1);
    }

    private void Import(UIApplication app)
    {
        Document? imported = null;
        try
        {
            using var request = JsonDocument.Parse(File.ReadAllText(Local("request.json")));
            var data = request.RootElement;
            string name = data.GetProperty("ifc").GetString() ?? "";
            string basis = data.GetProperty("basis").GetString() ?? "";
            if (!Regex.IsMatch(name, @"^M[0-6]_(Parts|Use)\.ifc\z") || basis is not ("Net20" or "Archive" or "P36"))
                throw new InvalidDataException("Invalid review selection.");
            string source = Local(name);
            string digest = Convert.ToHexString(SHA256.HashData(File.ReadAllBytes(source)));
            if (!digest.Equals(data.GetProperty("sha256").GetString(), StringComparison.OrdinalIgnoreCase))
                throw new InvalidDataException("Input changed since launch.");
            int expected = data.GetProperty("expected").GetInt32();
            string title = basis + " " + Path.GetFileNameWithoutExtension(name);
            string destination = Local(title + ".rvt");
            if (File.Exists(destination))
                throw new IOException("The review project already exists.");
            Status(new { state = "IMPORTING", source, digest });
            imported = app.Application.OpenIFCDocument(source);
            int members = new FilteredElementCollector(imported).WhereElementIsNotElementType()
                .Count(e => e.Category?.CategoryType == CategoryType.Model && e.get_BoundingBox(null) != null);
            if (members == 0) throw new InvalidDataException("No model geometry was imported.");
            ElementId viewId;
            using (var t = new Transaction(imported, "Create thesis coordination view"))
            {
                t.Start();
                var family = new FilteredElementCollector(imported).OfClass(typeof(ViewFamilyType))
                    .Cast<ViewFamilyType>().First(f => f.ViewFamily == ViewFamily.ThreeDimensional);
                var view = View3D.CreateIsometric(imported, family.Id);
                view.Name = title + " - Coordination";
                view.ViewTemplateId = ElementId.InvalidElementId;
                view.DisplayStyle = DisplayStyle.ShadingWithEdges;
                view.DetailLevel = ViewDetailLevel.Fine;
                viewId = view.Id;
                if (t.Commit() != TransactionStatus.Committed)
                    throw new InvalidOperationException("Unable to save the 3D view.");
            }
            int matched = RecordMemberMap(imported, source, expected);
            imported.SaveAs(destination);
            Status(new { state = "SAVED", destination, expected, members, matched, digest });
            if (!imported.Close(false)) throw new IOException("Review project could not be closed after saving.");
            imported = null;
            var ui = app.OpenAndActivateDocument(destination);
            ui.ActiveView = (View3D)ui.Document.GetElement(viewId);
            ui.GetOpenUIViews().FirstOrDefault(v => v.ViewId == viewId)?.ZoomToFit();
            Status(new { state = "OPENED", destination, expected, members, matched, digest,
                         needsMemberReview = matched != expected,
                         activeView = ui.ActiveView.Name, version = app.Application.VersionBuild });
        }
        catch (Exception ex)
        {
            // An IFC load must never close the user's currently active document.
            Status(new { state = "FAILED", detail = ex.ToString() });
            TaskDialog.Show("OpenSees thesis review",
                ex.Message + Environment.NewLine + folder + Environment.NewLine +
                "For a manual review, create a new metric project, choose Insert > Link IFC, " +
                "then select the IFC in the folder above. Use the origin-to-origin position.");
        }
    }

    public Result OnShutdown(UIControlledApplication app)
    {
        review?.Dispose();
        return Result.Succeeded;
    }
}
