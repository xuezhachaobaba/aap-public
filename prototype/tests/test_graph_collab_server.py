"""Knowledge graph, collaboration layer, REST server, end-to-end scenario."""

from types import SimpleNamespace

import pytest

from aap.citation.graph import KnowledgeGraph
from aap.collab import Planner, Swarm, TaskStatus
from aap.demo.scenario import run_scenario
from aap.models import Verdict


class TestKnowledgeGraph:
    def test_edges_built(self, registry):
        kg = KnowledgeGraph(registry).build()
        assert len(kg.edges) == 5  # one citation per non-base artifact
        relations = {e.relation.value for e in kg.edges}
        assert {"extends", "compares-with", "reproduces"} <= relations

    def test_ancestry_walks_extends(self, registry):
        kg = KnowledgeGraph(registry).build()
        eff = registry.by_slug("effnet-lite-v2")
        chain = kg.method_ancestry(eff.aid, "m1")
        assert chain[0] == f"{eff.aid}#m1"
        assert chain[-1] == registry.by_slug("resnet-lite-v1").aid

    def test_confirmations_with_numeric_agreement(self, registry):
        kg = KnowledgeGraph(registry).build()
        eff = registry.by_slug("effnet-lite-v2")
        confirms = kg.confirmations(eff.aid)
        assert len(confirms) == 1
        assert confirms[0]["by"] == "repro-study-2026"
        assert all(d < 0.01 for d in confirms[0]["rel_delta"].values())

    def test_gap_detection(self, registry):
        kg = KnowledgeGraph(registry).build()
        gaps = {g["method"]: g["missing_evaluations"] for g in kg.find_gaps("cv.classification")}
        assert "mobilenet-eco" in gaps
        assert "imagenet-1k/top1_acc" in gaps["mobilenet-eco"]
        assert "effnet-lite-v2" not in gaps  # evaluated everywhere popular

    def test_coverage_matrix_shape(self, registry):
        kg = KnowledgeGraph(registry).build()
        matrix = kg.coverage_matrix("cv.classification")
        assert len(matrix) == 6
        assert "imagenet-1k/top1_acc" in matrix["effnet-lite-v2"]


class TestCollab:
    def test_planner_decomposition(self):
        graph = Planner().decompose("goal", "cv.classification")
        types = [t.type.value for t in graph.tasks]
        assert types == ["literature-survey", "verification", "analysis",
                         "composition", "human-review"]
        deps_ok = all(t.depends_on for t in graph.tasks if t.id != "t1")
        assert deps_ok

    def test_task_graph_ordering(self):
        graph = Planner().decompose("g", "d")
        first_ready = graph.ready()
        assert len(first_ready) == 1 and first_ready[0].id == "t1"  # the rest are blocked

    def test_swarm_completes(self, registry, pipeline):
        graph = Planner().decompose("Map the frontier", "cv.classification")
        run = Swarm(registry, pipeline).execute(graph)
        statuses = {t.status for t in graph.tasks}
        assert statuses == {TaskStatus.done}
        assert len(run.trace) >= 8

    def test_swarm_proposal_targets_verified_method(self, registry, pipeline):
        graph = Planner().decompose("g", "cv.classification")
        Swarm(registry, pipeline).execute(graph)
        compose = next(t for t in graph.tasks if t.type.value == "composition")
        proposal = compose.outputs["proposal"]
        assert proposal["method"] != "ghostnet-x"  # never propose on unverifiable work

    def test_missing_capability_blocks(self, registry, pipeline):
        from aap.collab import Swarm
        from aap.models import AgentIdentity, AgentKind
        # swarm with only a survey agent: downstream tasks block/stall, no crash
        swarm = Swarm(registry, pipeline,
                      agents=[AgentIdentity(name="OnlyScout", kind=AgentKind.researcher,
                                            capabilities=["survey"])])
        graph = Planner().decompose("g", "cv")
        swarm.execute(graph)
        statuses = {t.status for t in graph.tasks}
        assert TaskStatus.failed not in statuses
        survey = next(t for t in graph.tasks if t.type.value == "literature-survey")
        assert survey.status is TaskStatus.done
        verify = next(t for t in graph.tasks if t.type.value == "verification")
        assert verify.status is TaskStatus.blocked  # nobody can run it
        hr = next(t for t in graph.tasks if t.type.value == "human-review")
        assert hr.status is TaskStatus.pending  # never reached — upstream stalled


class TestServer:
    @pytest.fixture
    def client(self, tmp_path, monkeypatch):
        monkeypatch.setenv("AAP_STORE", str(tmp_path / "srv-store"))
        monkeypatch.setenv("AAP_SEED", "1")
        from fastapi.testclient import TestClient
        from aap.server import app as app_module
        app_module.registry.__init__(tmp_path / "srv-store")  # re-point the module singleton
        from aap.demo.seed import seed
        if len(app_module.registry) == 0:
            seed(app_module.registry)
        return TestClient(app_module.app)

    def test_root(self, client):
        r = client.get("/")
        assert r.status_code == 200 and r.json()["protocol"].startswith("Academic")

    def test_list_and_get(self, client):
        arts = client.get("/artifacts").json()
        assert len(arts) == 6
        one = client.get(f"/artifacts/{arts[0]['aid']}")
        assert one.status_code == 200 and one.json()["slug"] == arts[0]["slug"]

    def test_search_endpoint(self, client):
        r = client.post("/search", json={
            "domain": "cv.classification",
            "metric_filters": [{"benchmark": "imagenet-1k", "metric": "top1_acc",
                                "op": "gte", "value": 84.0}],
            "limit": 10})
        slugs = {h["slug"] for h in r.json()["hits"]}
        assert {"effnet-lite-v2", "vit-tiny-distill", "ghostnet-x"} <= slugs

    def test_verify_endpoint_rejects_ghostnet(self, client):
        ghost = next(a for a in client.get("/artifacts").json()
                     if a["slug"] == "ghostnet-x")
        r = client.post(f"/verify/{ghost['aid']}", json={"level": 2})
        assert r.json()["verdict"] == "reject"

    def test_verify_bad_level(self, client):
        arts = client.get("/artifacts").json()
        r = client.post(f"/verify/{arts[0]['aid']}", json={"level": 5})
        assert r.status_code == 422

    def test_gaps_endpoint(self, client):
        r = client.get("/kg/gaps", params={"domain": "cv.classification"})
        assert r.status_code == 200 and r.json()["gaps"]

    def test_collab_plan(self, client):
        r = client.post("/collab/plan", params={"goal": "g", "domain": "cv"})
        tasks = r.json()["tasks"]
        assert tasks[0]["capability"] == "survey"

    def test_unknown_artifact_404(self, client):
        assert client.get("/artifacts/aap:0000000000000000").status_code == 404


class TestScenario:
    def test_end_to_end(self, tmp_path):
        report = run_scenario(str(tmp_path / "e2e"), verbose=False)
        assert report.registry_size == 6

        v = {k: x["verdict"] for k, x in report.pipeline.items()}
        assert v["ghostnet-x"] == "reject"           # fabricated metric caught at L2
        assert v["mobilenet-eco"] == "minor-revision"  # SOTA overclaim → revision
        assert v["effnet-lite-v2"] == "needs-human"  # honest → human triage
        assert report.pipeline["effnet-lite-v2"]["verified"]

        assert len(report.disputes) == 2
        assert report.disputes[0]["status"] == "resolved-by-arbiter"
        assert report.disputes[1]["status"] == "escalated-to-human"

        assert report.gaps, "gap detection found nothing"
        assert any("proposal" in line or "DONE" for line in report.swarm_trace)
        assert report.reputation  # ledger has events

    def test_route_label_shows_verdict_not_verified_flag(self, tmp_path):
        """The demo log label must be the routing verdict; 'verified' (L1+L2
        pass, a search-only notion) may only appear as a suffix annotation."""
        from aap.demo.scenario import route_label

        report = run_scenario(str(tmp_path / "labels"), verbose=False)
        by_verdict = {x["verdict"]: x for x in report.pipeline.values()}
        # a minor-revision artifact that passed L1+L2 (mobilenet-eco):
        res = SimpleNamespace(verdict=Verdict(by_verdict["minor-revision"]["verdict"]),
                              verified=by_verdict["minor-revision"]["verified"])
        assert res.verified and res.verdict == Verdict.minor
        label = route_label(res)
        assert label.startswith("minor-revision")
        assert "L2-verified" in label
        # a rejected artifact (ghostnet-x) shows reject, no verified annotation:
        res2 = SimpleNamespace(verdict=Verdict(by_verdict["reject"]["verdict"]),
                               verified=by_verdict["reject"]["verified"])
        assert not res2.verified
        assert route_label(res2) == "reject"

    def test_report_json_serializable(self, tmp_path):
        import json
        report = run_scenario(str(tmp_path / "e2e2"), verbose=False)
        parsed = json.loads(report.to_json())
        assert parsed["registry_size"] == 6
