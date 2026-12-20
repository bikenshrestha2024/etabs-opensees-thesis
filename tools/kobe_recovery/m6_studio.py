"""Publish M6 review projects only. The nonlinear solution remains in OpenSeesPy."""

import argparse
import html
import json

if __package__:
    from . import m6_live as live
    from .m6_checks import selected as check_selection
else:
    import m6_live as live
    from m6_checks import selected as check_selection


def verify_revision(path, model):
    # Let the prepared modal adapter configure the numerical libraries before importing NumPy.
    if __package__:
        from . import m6_joint_checks
    else:
        import m6_joint_checks
    m6_joint_checks.verify_revision(path, model)


def review_header(home):
    uri = html.escape((home / "Progress.html").as_uri(), quote=True)
    links = " · ".join(
        f'<a href="{html.escape((home / path).resolve().as_uri(), quote=True)}">{label}</a>'
        for path, label in live.review_links(home)
    )
    return (
        f'<p><a href="{uri}">{live.trial_title(home)} | M6 Kobe XY and YX, live timing and reports</a></p>'
        f"<p><strong>{live.trial_note(home)}</strong></p>"
        "<p>Studio shows the geometry and damper layout. The linked OpenSeesPy trial defines the wall materials.</p>"
        f'<nav>{links}</nav><iframe title="M6 progress" style="width:100%;height:355px;border:0" src="{uri}"></iframe>'
    )


def publish(shared=False, peak=False, fallback=False):
    import modal as m

    from components.nonlinear_time_history.source_model_handoff import (
        source_file_fingerprints,
    )
    from components.ui.opensees_studio_fvd import link_taylor_fvd_review
    from components.ui.opensees_studio_project import write_case_project
    from components.ui.opensees_studio_runs import publish_results_page

    case = m.edge_case("M6")
    home = live.report_root(case.root.parents[1], shared, peak, fallback)
    binding = live.report_metadata(home)
    if shared or peak or fallback:
        verify_revision(home / "Modal_96" / "Demand.json", case.model_sha256)
        folder = home / "Layouts" / "M6"
        if folder.resolve() != folder:
            raise ValueError("Require a separate local review folder")
        if not folder.exists():
            m.stage_existing_model_sources(
                case.root,
                folder,
                expected_fingerprints=source_file_fingerprints(case.root),
            )
        import shutil

        layout = "Outrigger_Layout.json"
        if not (folder / layout).exists():
            shutil.copy2(case.root / layout, folder / layout)
        if m.digest(case.root / layout) != m.digest(folder / layout):
            raise ValueError("M6 review layout mismatch")
        case = m.load_case(folder)
        if case.root != folder or len(case.payload["supports"]) != 32:
            raise ValueError("Wrong M6 review folder or support count")
    sizing = home / "Sizing" / "Selected" / "Sizing.json"
    plan = m.read(home / "Sizing" / "Plan.json")
    selected = check_selection(home / "Sizing", plan, m.digest)
    assert selected["model"] == case.model_sha256 and selected["source"] == m.digest(
        m.BOOK
    )
    source = source_file_fingerprints(case.root)
    generated = {
        "OpenSees_Complete_Story_Masters_V118.csv",
        "OpenSees_Complete_Element_Map_V118.json",
    }
    assert set(source) - plan["source_sha256"].keys() <= generated
    assert all(source[k] == v for k, v in plan["source_sha256"].items())
    review = link_taylor_fvd_review(case, m.BOOK)
    profile = m.read(review)
    assert len(profile["assignments"]) == len(plan["links"]) == 40
    for link in plan["links"]:
        item = profile["assignments"]["SOLVER:" + str(link["tag"])]
        p = selected["groups"][link["group"]]
        assert item["source_nodes"] == link["nodes"]
        params = item["parameters"]
        assert (
            params["K"] == p["K"] and params["alpha"] == p["alpha"] and p["Cd"] == 5471
        )
        params["Cd"] = p["Cd"]
        item["citation"] = (
            "M6 edge-beam screening, nominal research trial. Group "
            + link["group"]
            + " "
            + link["bay"]
        )
        params["source_provenance"]["groups"][0].update(
            source="M6 selected screen " + m.digest(sizing), setup=item["citation"]
        )
    profile["m6_screen_sha256"] = m.digest(sizing)
    profile["taylor_bound"] = "M6 screened nominal"
    m.atomic_json(review, profile)
    page = publish_results_page(case)
    if not page.resolve().is_relative_to(home):
        raise ValueError("Studio results page outside selected trial")
    content = page.read_text(encoding="utf8")
    assert case.model_sha256 in content and "</h1>" in content
    header = review_header(home)
    if header not in content:
        page.write_text(
            content.replace("</h1>", "</h1>" + header, 1),
            encoding="utf8",
        )
    saved = {}
    for suffix in (".ospj", ".osmodel"):
        path = write_case_project(
            case, suffix, output_dir=page.parent.parent, linked_results=page
        )
        if not path.resolve().is_relative_to(home):
            raise ValueError("Studio project outside selected trial")
        data = m.read(path)
        info = m.read(path.with_suffix(".materials.json"))
        assert page.as_uri() in json.dumps(data)
        assert not info["fvd_override_problems"] and info[
            "studio_project_sha256"
        ] == m.digest(path)
        tags = {r["tag"]: r["nodes"] for r in plan["links"]}
        assert tags == {
            r["studio_element"]: r["nodes"] for r in info["fvd_reference_materials"]
        }
        assert all(
            r["Cd_kN_s_m_alpha"] == 5471 and r["alpha"] == 0.4
            for r in info["fvd_reference_materials"]
        )
        portable = suffix == ".osmodel"
        actual = {
            e["id" if portable else "tag"]: e["nodes"]
            for e in data["elements"]
            if e.get("type") == "TwoNodeLink" or e.get("kind") == "damper"
        }
        assert actual == tags
        assert len(data["diaphragms" if portable else "constraints"]) == 25
        saved[suffix] = {"file": str(path), "sha256": m.digest(path)}
        print(path, flush=True)
    assert source_file_fingerprints(case.root) == source
    live.check_wall(home, binding)
    m.atomic_json(
        home / "Studio.json",
        dict(
            projects=saved,
            model=case.model_sha256,
            shared_page=str(page),
            screen=m.digest(sizing),
            **binding,
        ),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    revision = parser.add_mutually_exclusive_group()
    revision.add_argument("--shared", action="store_true")
    revision.add_argument(
        "--peak",
        action="store_true",
        help="Shared joints and compression peak fit, diagnostic only",
    )
    revision.add_argument(
        "--fallback",
        action="store_true",
        help="Conditional reversal recovery diagnostic",
    )
    opts = parser.parse_args()
    publish(opts.shared, opts.peak, opts.fallback)
