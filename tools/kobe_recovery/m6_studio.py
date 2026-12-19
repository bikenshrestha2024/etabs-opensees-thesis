"""Publish M6 review projects only. The nonlinear solution remains in OpenSeesPy."""

import json
import modal as m
from m6_checks import selected as check_selection
from components.ui.opensees_studio_project import write_case_project
from components.ui.opensees_studio_runs import publish_results_page
from components.ui.opensees_studio_fvd import link_taylor_fvd_review
from components.nonlinear_time_history.source_model_handoff import (
    source_file_fingerprints,
)


def publish(shared=False):
    case = m.edge_case("M6")
    home = case.root.parents[1]
    if shared:
        from m6_joint_checks import verify_revision

        home = home / "Load_Path" / "SharedPair"
        verify_revision(home / "Modal_96" / "Demand.json", case.model_sha256)
        folder = home / "Layouts" / "M6"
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
    html = page.read_text(encoding="utf8")
    assert case.model_sha256 in html and "</h1>" in html
    uri = (home / "Progress.html").as_uri()
    title = "Shared node trial" if shared else "Interpolated attachment trial"
    if uri not in html:
        page.write_text(
            html.replace(
                "</h1>",
                f'</h1><p><a href="{uri}">{title} | M6 Kobe XY and YX, live timing and reports</a></p><iframe title="M6 progress" style="width:100%;height:355px;border:0" src="{uri}"></iframe>',
                1,
            ),
            encoding="utf8",
        )
    saved = {}
    for suffix in (".ospj", ".osmodel"):
        path = write_case_project(case, suffix, linked_results=page)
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
        saved[suffix] = dict(file=str(path), sha256=m.digest(path))
        print(path, flush=True)
    assert source_file_fingerprints(case.root) == source
    m.atomic_json(
        home / "Studio.json",
        dict(
            projects=saved,
            model=case.model_sha256,
            shared_page=str(page),
            screen=m.digest(sizing),
        ),
    )


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--shared", action="store_true")
    publish(parser.parse_args().shared)
