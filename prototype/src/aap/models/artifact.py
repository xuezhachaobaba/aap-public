"""Layer 1 — Representation: the AAP artifact ontology.

A :class:`Artifact` is the machine-readable unit of scholarly communication.
It replaces the natural-language paper *core* with typed, verifiable fields:

- ``claims``        falsifiable statements, each backed by typed metrics;
- ``methods``       reusable modules with explicit interfaces;
- ``assets``        content-addressed research artifacts (code, weights, data);
- ``repro``         the reproduction contract consumed by layer-2 verifiers;
- ``citations``     fine-grained URNs into other artifacts.

The human-readable paper does not disappear — it is referenced as one more
asset (``type="doc"``) rather than being the primary carrier.
"""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
import re
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, PrivateAttr, model_validator

from ..ids import compute_aid, is_aid, parse_urn, urn_for

ARTIFACT_SCHEMA = "aap-artifact/1.0"


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


# v1.6 §4.7 — controlled contribution vocabulary.  SHOULD-level: free text is
# still accepted as a supplement, but venues/tools can rely on these tokens
# for machine-readable author profiles.
CONTRIBUTION_ROLES = frozenset({
    "conceptualization", "methodology", "software", "experiment-execution",
    "validation", "reproduction", "formal-analysis", "investigation",
    "data-curation", "writing", "visualization", "supervision", "review",
})


class PrincipalRef(StrictModel):
    """The human principal behind an agent author (v1.6 §4.7).

    Accountability anchor, not liability transfer: the principal is who signs
    off on the agent's declarations (see trust.attestation) — academic
    responsibility still follows human authors and institutional policy."""

    name: str
    orcid: str | None = None


class GenerationBlock(StrictModel):
    """How an agent author's content was produced (v1.7 §4.9).

    Anchored on the *Actor*, never on the envelope: generation is a spectrum
    (purely human, human-guided, agent-executed, mixed teams) and the field's
    presence-or-absence encodes it — a purely human artifact has no agent
    authors and therefore no generation blocks.  Deliberately NOT a boolean
    ``is_ai_generated`` (lossy and unverifiable); deliberately declarative,
    same evidence family as EnvironmentBlock/run-record: it states "how the
    content was written", raises fabrication cost, and proves nothing."""

    model_id: str
    model_version: str | None = None
    #: sampling parameters that affect output (temperature, top_p, …);
    #: open key set, SHOULD stay limited to output-affecting knobs
    params: dict[str, float] = Field(default_factory=dict)
    #: protocol-side prompt template the agent operated under (§5.4) — makes
    #: agent behaviour comparable under the same template version
    template_urn: str | None = Field(default=None, examples=["aap:prompt/reproduce.artifact@1"])
    generated_at: datetime | None = None


class Actor(StrictModel):
    """A human or agent author. AAP assumes mixed human/agent authorship."""

    name: str
    kind: Literal["human", "agent"] = "human"
    orcid: str | None = None
    agent_id: str | None = None  # aap-agent URN, required for kind="agent"
    contribution: str | None = None  # SHOULD be a CONTRIBUTION_ROLES token; free text allowed as supplement
    principal: PrincipalRef | None = None  # v1.6: agent authors only
    generation: GenerationBlock | None = None  # v1.7: agent authors only (§4.9)

    @model_validator(mode="after")
    def _agent_needs_identity(self) -> "Actor":
        if self.kind == "agent" and not self.agent_id:
            raise ValueError("agent authors must carry agent_id")
        if self.kind == "human":
            if self.principal is not None:
                raise ValueError("principal is the accountability anchor of agent authors; "
                                 "a human author is their own principal")
            if self.generation is not None:
                raise ValueError("generation provenance describes agent-produced content; "
                                 "human authors are their own provenance")
        return self


class SoftwarePackage(StrictModel):
    """One pinned dependency of the producing environment (v1.6 §4.8)."""

    name: str
    version: str


class EnvironmentSoftware(StrictModel):
    packages: list[SoftwarePackage] = Field(default_factory=list)
    lockfile_ref: str | None = Field(default=None, description="asset URN of the lockfile")
    container_digest: str | None = Field(default=None, examples=["sha256:1f2e…"])


class EnvironmentHardware(StrictModel):
    """Hardware/firmware configuration.  Hardware-produced results SHOULD
    declare at least ``model`` and ``firmware_version`` — firmware version is
    the hardware analogue of a dependency lockfile."""

    model: str | None = None
    firmware_version: str | None = None
    driver: str | None = None
    accelerator: str | None = None


class EnvironmentMeasurement(StrictModel):
    """How the data was produced (procedure, sensor) — declared, not proven."""

    procedure_ref: str | None = None
    sensor: str | None = None
    notes: str | None = None


class EnvironmentBlock(StrictModel):
    """Typed environment declaration (v1.6 §4.8): software / hardware /
    measurement.  A *declarative* evidence block — it raises the cost of
    fabrication and makes contradictions machine-checkable; it is not a proof
    that the declared environment produced the numbers."""

    software: EnvironmentSoftware = Field(default_factory=EnvironmentSoftware)
    hardware: EnvironmentHardware = Field(default_factory=EnvironmentHardware)
    measurement: EnvironmentMeasurement = Field(default_factory=EnvironmentMeasurement)

    def is_empty(self) -> bool:
        return (not self.software.packages and self.software.lockfile_ref is None
                and self.software.container_digest is None
                and self.hardware.model is None and self.hardware.firmware_version is None
                and self.hardware.driver is None and self.hardware.accelerator is None
                and self.measurement.procedure_ref is None and self.measurement.sensor is None
                and self.measurement.notes is None)

    def flat_summary(self) -> dict[str, str]:
        """Flatten to a comparable ``key -> value`` view for cross-checks
        (L1 run-record consistency compares these keys against snapshots)."""
        out: dict[str, str] = {}
        for p in self.software.packages:
            out[f"software:pkg:{p.name}"] = p.version
        if self.software.lockfile_ref:
            out["software:lockfile_ref"] = self.software.lockfile_ref
        if self.software.container_digest:
            out["software:container_digest"] = self.software.container_digest
        for f in ("model", "firmware_version", "driver", "accelerator"):
            v = getattr(self.hardware, f)
            if v is not None:
                out[f"hardware:{f}"] = v
        if self.measurement.sensor:
            out["measurement:sensor"] = self.measurement.sensor
        return out


class MetricReport(StrictModel):
    """A single measured number with enough context to be compared.

    This is the field that outlaws "achieves SOTA on several datasets":
    a metric without benchmark, indicator, and uncertainty is rejected at L1.
    """

    benchmark: str = Field(examples=["imagenet-1k", "glue-mnli", "math-500"])
    metric: str = Field(examples=["top1_acc", "params_m", "f1"])
    value: float
    unit: str | None = None
    dataset_doi: str | None = None
    ci_low: float | None = None
    ci_high: float | None = None
    n_seeds: int | None = Field(default=None, ge=1)
    higher_is_better: bool = True
    # v1.6 §4.8: dict[str, str] is the original (back-compatible) free-keyed
    # form and serializes identically for old envelopes; EnvironmentBlock is
    # the typed form.  An all-empty block is AID-equivalent to the default.
    environment: dict[str, str] | EnvironmentBlock = Field(default_factory=dict)

    @property
    def has_uncertainty(self) -> bool:
        return self.ci_low is not None and self.ci_high is not None

    @property
    def metric_key(self) -> str:
        return f"{self.benchmark}/{self.metric}"

    def environment_summary(self) -> dict[str, str]:
        """Comparable view of the declared environment, for cross-checks."""
        if isinstance(self.environment, dict):
            return self.environment
        return self.environment.flat_summary()


class ClaimType(str, Enum):
    performance = "performance"
    capability = "capability"
    ablation = "ablation"
    theoretical = "theoretical"
    safety = "safety"
    fairness = "fairness"


class Claim(StrictModel):
    id: str = Field(pattern=r"^c[0-9]+$")
    type: ClaimType
    statement: str
    metrics: list[MetricReport] = Field(default_factory=list)
    evidence: list[str] = Field(default_factory=list)  # asset ids
    sota: bool | None = None  # explicit SOTA assertion, checked at L3
    sota_scope: dict[str, float | str] = Field(default_factory=dict)
    # v1.6 §4.7: claim-level accountability.  Each entry MUST resolve to an
    # author of this envelope (orcid, agent_id, or "0"-based index).  Absent
    # means all authors are jointly responsible — backward compatible, and
    # *not* a new check obligation (R1's G(a) is unchanged).
    responsible: list[str] | None = None

    @model_validator(mode="after")
    def _performance_needs_metrics(self) -> "Claim":
        if self.type in (ClaimType.performance, ClaimType.ablation) and not self.metrics:
            raise ValueError(f"claim {self.id}: performance/ablation claims must carry metrics")
        return self


class MethodComponent(StrictModel):
    """A reusable module. ``interface`` is a machine-checkable call signature."""

    id: str = Field(pattern=r"^m[0-9]+$")
    name: str
    description: str
    interface: str | None = Field(default=None, examples=["encode(x: Tensor[bs,3,224,224]) -> Tensor[bs,d]"])
    entrypoint: str | None = Field(default=None, examples=["pkg.methods:Encoder.encode"])
    hyperparams: dict[str, Any] = Field(default_factory=dict)


class AssetType(str, Enum):
    code = "code"
    weights = "weights"
    dataset = "dataset"
    env = "env"
    repro_script = "repro-script"
    doc = "doc"
    run_record = "run-record"  # v1.6 §4.8: how the reported numbers were produced
    other = "other"


class RunRecordDetail(StrictModel):
    """Typed payload of a ``run-record`` asset (v1.6 §4.8).

    Declarative evidence: logs, seeds, timestamps and a run-time environment
    snapshot.  Fabricable by design — its protocol value is (a) raising the
    cost of fabrication and (b) leaving machine-checkable contradictions via
    the L1 ``run-record-consistency`` cross-check."""

    environment_ref: str = Field(description='"benchmark/metric" key of the metric '
                                             'whose declared environment this run used')
    config_digest: str = Field(description="digest of the run configuration")
    rng_seeds: list[int] = Field(default_factory=list)
    started_at: datetime | None = None
    finished_at: datetime | None = None
    #: observed run-time environment; keys overlapping the referenced metric's
    #: environment summary must agree or L1 warns
    env_snapshot: dict[str, str] = Field(default_factory=dict)


class Asset(StrictModel):
    id: str = Field(pattern=r"^a[0-9]+$")
    type: AssetType
    uri: str = Field(examples=["inline:", "https://github.com/...", "doi:10.5281/zenodo.1"])
    license: str | None = None
    sha256: str | None = Field(default=None, min_length=64, max_length=64, pattern=r"^[0-9a-fA-F]{64}$")
    version: str | None = None
    run_record: RunRecordDetail | None = None  # required iff type == "run-record"
    # Content for `inline:` assets is stored by the registry's asset store,
    # keyed by the artifact AID + asset id, never serialized in the envelope.

    @model_validator(mode="after")
    def _inline_asset_needs_digest(self) -> "Asset":
        if self.uri.startswith("inline:") and not self.sha256:
            raise ValueError("inline assets must declare a SHA-256 digest")
        if (self.type is AssetType.run_record) != (self.run_record is not None):
            raise ValueError("run-record detail is required for (and only for) "
                             "type='run-record' assets")
        return self


class ReproResources(StrictModel):
    """Declared resource prerequisites of the reproduction contract (v1.7 §5.3).

    Declarative, not enforced: a verifier that *knows* its own capacity and
    cannot satisfy a declared dimension follows the existing
    "execution impossible" semantics (unsupported → needs-human); a verifier
    without capacity information proceeds as before.  No new routing exit."""

    vram_gb: float | None = Field(default=None, ge=0)
    cpu_ram_gb: float | None = Field(default=None, ge=0)
    gpus: int | None = Field(default=None, ge=1)
    disk_gb: float | None = Field(default=None, ge=0)

    def exceeds(self, capacity: "ReproResources") -> list[str]:
        """Dimensions on which the declaration exceeds the given capacity."""
        out = []
        for f in ("vram_gb", "cpu_ram_gb", "gpus", "disk_gb"):
            need, have = getattr(self, f), getattr(capacity, f)
            if need is not None and have is not None and need > have:
                out.append(f"{f}: declared {need} > capacity {have}")
        return out

    def is_empty(self) -> bool:
        return all(getattr(self, f) is None for f in ("vram_gb", "cpu_ram_gb", "gpus", "disk_gb"))


class ReproSpec(StrictModel):
    """The reproduction contract: what to run and what numbers to expect."""

    command: list[str] = Field(examples=[["python", "repro.py"]])
    entrypoint_asset: str  # asset id of type repro-script or code
    timeout_s: int = Field(default=120, ge=1, le=3600)
    expect_metrics: list[str] = Field(description="metric names the run must print as JSON")
    tolerance: float = Field(default=0.01, gt=0, description="max |reproduced - reported| / max(|reported|, 1e-9)")
    # v1.3 execution-venue vocabulary.  Only ``local-sandbox`` is implemented;
    # the others are *declarable* so evidence can name what actually ran and
    # policies can set minimum acceptable venues.
    venue: Literal["local-sandbox", "api", "tee-enclave", "he-pipeline"] = "local-sandbox"
    #: dataset declaration ids this contract needs; empty = all ``eval``-role datasets
    requires_datasets: list[str] = Field(default_factory=list)
    #: v1.7 §5.3 declarative resource prerequisites (see ReproResources)
    resources: ReproResources | None = None


class GuidePitfall(StrictModel):
    """A matchable failure signature plus what the author knows about it.

    Pitfalls are *data*: L2 may attach them as diagnostic hints when a run
    fails with a matching symptom, but they never change a check status —
    a hint is not an exemption."""

    phase: Literal["install", "data", "repro", "eval"] = "repro"
    symptom: str = Field(description="substring that appears in stdout/stderr on failure")
    cause: str
    workaround: str


class Prerequisite(StrictModel):
    kind: Literal["env", "skill", "access", "hardware"] = "env"
    detail: str


class GuideProcessing(StrictModel):
    """Reading requirements (v1.7 §4.10) — facts about *this artifact*, never
    parameters for the reader.  A weak agent uses them to decide on its own
    whether to chunk, delegate, or escalate; the envelope deliberately carries
    no default LLM settings (temperature, top_k, max_output, context_window)
    — those are reader policy, and author-suggested values would be a soft
    injection channel (§5.4 invariants) and reader-property misplacement."""

    min_context_tokens: int | None = Field(default=None, ge=1,
                                           description="lower bound for faithfully processing guide + claims")
    required_skills: list[str] = Field(default_factory=list)

    def is_empty(self) -> bool:
        return self.min_context_tokens is None and not self.required_skills


class Guide(StrictModel):
    """Typed procedural guidance for agents (v1.4) — reading order,
    prerequisites, known pitfalls.  Everything here is content: AID-covered,
    L1-shape-checked, and explicitly *never* routing-relevant.  Free-form
    prompts-to-the-verifier are deliberately out of the envelope; agents are
    driven by protocol-side prompt templates (:mod:`aap.prompts`) that render
    author fields inside untrusted-data markers."""

    reading_path: list[str] = Field(default_factory=list,
                                    description="ordered URNs: which claim/method/asset to read first")
    prerequisites: list[Prerequisite] = Field(default_factory=list)
    pitfalls: list[GuidePitfall] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)
    processing: GuideProcessing | None = None  # v1.7 §4.10

    @model_validator(mode="after")
    def _reading_path_resolves(self) -> "Guide":
        for urn in self.reading_path:
            parse_urn(urn)  # raises with a clear message
        return self

    def matches(self, failure_text: str) -> list[dict]:
        """Pitfalls whose symptom appears in ``failure_text`` (diagnostic hints)."""
        low = failure_text.lower()
        return [{"phase": p.phase, "symptom": p.symptom,
                 "cause": p.cause, "workaround": p.workaround}
                for p in self.pitfalls if p.symptom.lower() in low]

    def is_empty(self) -> bool:
        return not (self.reading_path or self.prerequisites
                    or self.pitfalls or self.notes
                    or (self.processing is not None and not self.processing.is_empty()))


class DatasetAvailability(str, Enum):
    embedded = "embedded"                    # shipped with the artifact (inline asset)
    downloadable = "downloadable"            # fetchable from location (checksum pinned)
    api = "api"                              # queryable endpoint; contract runs against it
    application_required = "application-required"  # token/credential granted on request
    restricted = "restricted"                # exists but not obtainable (governance/legal)


class DataAccessAuth(StrictModel):
    """How to request access for ``application-required`` datasets (v1.3).

    Requests are typed protocol messages from an agent identity; grants are
    recorded in a :class:`aap.trust.data_access.DataGrantLedger` and become
    part of L2 evidence (scope, expiry, nonce)."""

    kind: Literal["token-on-request"] = "token-on-request"
    apply_to: str = Field(examples=["mailto:data@example.org", "aap-agent:steward#1234"])
    scope: str = "reproduction of the declaring artifact only"
    note: str | None = None


class DatasetManifest(StrictModel):
    """Content anchor for datasets whose payload is not exposed.

    Pins *which* dataset a claim refers to even when bytes cannot be shipped:
    cryptographic schemes (HE/TEE) verify computation over ciphertexts, not
    dataset identity — the manifest is where identity lives."""

    content_hash: str = Field(min_length=64, max_length=64,
                              pattern=r"^[0-9a-fA-F]{64}$")
    curator: str = Field(examples=["hospital-x data stewardship office"])
    n_items: int | None = Field(default=None, ge=0)
    attestation_ref: str | None = Field(default=None, examples=["https://…/manifest.sig"])


class DatasetDeclaration(StrictModel):
    id: str = Field(pattern=r"^d[0-9]+$")
    name: str
    role: Literal["train", "eval", "aux"] = "eval"
    availability: DatasetAvailability
    location: str | None = Field(default=None,
                                 examples=["inline:", "https://…", "doi:10.5281/…"])
    sha256: str | None = Field(default=None, min_length=64, max_length=64,
                               pattern=r"^[0-9a-fA-F]{64}$")
    license: str | None = None
    auth: DataAccessAuth | None = None
    manifest: DatasetManifest | None = None

    @model_validator(mode="after")
    def _availability_shape(self) -> "DatasetDeclaration":
        needs_location = {DatasetAvailability.embedded, DatasetAvailability.downloadable,
                          DatasetAvailability.api}
        if self.availability in needs_location and not self.location:
            raise ValueError(f"{self.availability.value} dataset needs a location")
        if self.availability is DatasetAvailability.embedded and not self.sha256:
            raise ValueError("embedded dataset needs a sha256")
        if self.availability is DatasetAvailability.application_required and not self.auth:
            raise ValueError("application-required dataset needs auth declaration")
        return self


class CitationRelation(str, Enum):
    extends = "extends"
    uses_method = "uses-method"
    uses_dataset = "uses-dataset"
    reproduces = "reproduces"
    confirms = "confirms"
    contradicts = "contradicts"
    compares_with = "compares-with"


class SemanticCitation(StrictModel):
    """A citation anchored to a piece of another artifact, not its title page."""

    target: str = Field(description="URN: aap:<aid>[#claim=c1|#method=m1|#asset=a1]")
    relation: CitationRelation
    note: str | None = None

    @model_validator(mode="after")
    def _target_is_urn(self) -> "SemanticCitation":
        parse_urn(self.target)  # raises ValueError with a clear message
        return self


class EthicsStatement(StrictModel):
    ethics_review: str | None = None
    dual_use: str | None = None
    data_governance: str | None = None
    co2_kg: float | None = None


class UsagePolicy(StrictModel):
    """Machine-consumption policy declaration (v1.7 §4.12).

    Licenses bound humans and law; this binds machine use (training,
    redistribution).  It is the author's declaration — acceptance and
    enforcement belong to venues and deployments, violation detection is out
    of protocol, and the field never participates in routing.  An *absent*
    policy MUST NOT be read as ``allow``: the default reading is ``ask``."""

    machine_training: Literal["allow", "deny", "ask"] = "ask"
    redistribution: Literal["allow", "deny", "ask", "inherit-license"] = "ask"


class Artifact(StrictModel):
    """The AAP artifact envelope (``aap-artifact/1.0``)."""

    schema_id: Literal["aap-artifact/1.0"] = ARTIFACT_SCHEMA
    slug: str = Field(pattern=r"^[a-z0-9][a-z0-9-]*$", examples=["effnet-lite-v2"])
    title: str
    abstract_human: str = Field(description="human-readable abstract; optional in the far future")
    domain: str = Field(examples=["cv.classification", "nlp.reasoning"])
    research_problem: str
    contributions: list[str] = Field(min_length=1)
    authors: list[Actor] = Field(min_length=1)
    keywords: list[str] = Field(default_factory=list)
    claims: list[Claim] = Field(min_length=1)
    methods: list[MethodComponent] = Field(default_factory=list)
    assets: list[Asset] = Field(min_length=1)
    repro: ReproSpec | None = None
    citations: list[SemanticCitation] = Field(default_factory=list)
    datasets: list[DatasetDeclaration] = Field(default_factory=list)
    guide: Guide | None = None
    limitations: list[str] = Field(default_factory=list)
    ethics: EthicsStatement | None = None
    license: str | None = None
    version: str = "1.0.0"
    # Bookkeeping about *how the numbers entered the registry*, not about the
    # claims themselves: third-party archives (e.g. leaderboard dumps) report
    # empirical numbers without reproduction contracts.  Excluded from the AID
    # payload (see core_payload) so old artifacts keep their identifiers; two
    # envelopes differing only in evidence provenance therefore share an AID —
    # the registry treats identical claim content as one artifact.
    evidence_provenance: Literal["submission", "external-evidence"] = "submission"
    # v1.7 §4.11 — lineage: AIDs of the artifact content this envelope
    # supersedes (usually exactly one).  Unlike other v1.7 additions this
    # field PARTICIPATES in the AID hash: lineage is a content claim (like
    # citations), and two envelopes with identical content but different
    # lineage are different content.
    supersedes: list[str] | None = None
    # v1.7 §4.12 — machine-consumption policy (equivalence-eliminated when unset)
    usage_policy: UsagePolicy | None = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    @model_validator(mode="after")
    def _supersedes_are_aids(self) -> "Artifact":
        for aid in self.supersedes or []:
            if not is_aid(aid):
                raise ValueError(f"supersedes entries must be full AIDs (aap:…16 hex), got {aid!r}")
            if aid == self.aid:
                raise ValueError("an artifact cannot supersede itself")
        return self

    @model_validator(mode="after")
    def _repro_contract_covers_empirical_metrics(self) -> "Artifact":
        empirical = {f"{m.benchmark}/{m.metric}"
                     for c in self.claims
                     if c.type in (ClaimType.performance, ClaimType.ablation)
                     for m in c.metrics}
        if empirical:
            if self.repro is None:
                if self.evidence_provenance != "external-evidence":
                    raise ValueError("empirical claims require a reproduction contract")
            else:
                expected = set(self.repro.expect_metrics)
                missing = sorted(empirical - expected)
                if missing:
                    raise ValueError(f"repro.expect_metrics missing reported metrics: {missing}")
        if self.repro is not None and not self.repro.expect_metrics:
            raise ValueError("reproduction contracts must declare at least one expected metric")
        return self

    @model_validator(mode="after")
    def _claim_responsibility_resolves(self) -> "Artifact":
        """v1.6 §4.7: every claims[].responsible entry must name an author of
        this envelope (orcid, agent_id, or "0"-based index)."""
        anchors = {a.orcid for a in self.authors if a.orcid}
        anchors |= {a.agent_id for a in self.authors if a.agent_id}
        anchors |= {str(i) for i in range(len(self.authors))}
        for c in self.claims:
            for ref in c.responsible or []:
                if ref not in anchors:
                    raise ValueError(f"claim {c.id}: responsible {ref!r} does not "
                                     "match any author (orcid, agent_id, or index)")
        return self

    # ---- derived -------------------------------------------------------

    _aid_cache: str | None = PrivateAttr(default=None)

    def model_copy(self, *args, **kwargs) -> "Artifact":
        """Copies start with an empty identity cache: the common pattern is
        ``copy = art.model_copy(deep=True); copy.field = ...``, and the copy's
        AID must reflect its (possibly mutated) content, not the original's."""
        clone = super().model_copy(*args, **kwargs)
        clone._aid_cache = None
        return clone

    @property
    def aid(self) -> str:
        """Deterministic content-addressed identifier (see :mod:`aap.ids`).

        Cached per instance: artifacts are treated as immutable (changes go
        through ``model_copy``), so the hash never needs recomputing.  This
        matters — hot paths (search, index build, L3) touch ``aid`` per peer."""
        if self._aid_cache is None:
            self._aid_cache = compute_aid(self.core_payload())
        return self._aid_cache

    def core_payload(self) -> dict:
        """Everything that participates in identity (metadata + content, not bookkeeping).

        v1.3 extension rule (the R5-compliant pattern): additive optional
        fields leave the identity of artifacts that do not use them untouched —
        empty ``datasets`` and default-valued ``repro`` extensions are dropped
        from the payload, so pre-v1.3 envelopes hash identically.  v1.4 applies
        the same rule to ``guide``; v1.6 to ``Actor.principal``,
        ``claims[].responsible``, ``Asset.run_record`` and all-empty
        ``EnvironmentBlock``; v1.7 to ``Actor.generation``, ``guide.processing``,
        ``repro.resources`` and ``usage_policy`` (all: absent == not declared).
        Exception by design: ``supersedes`` PARTICIPATES in the hash — lineage
        is a content claim, like citations.  Semantically an absent declaration
        and an explicitly empty one are the same content and share an AID."""
        d = self.model_dump(mode="json", exclude={"created_at", "evidence_provenance"})
        if not d.get("datasets"):
            d.pop("datasets", None)
        if d.get("guide") is None or (d.get("guide") and Guide(**d["guide"]).is_empty()):
            d.pop("guide", None)
        repro = d.get("repro")
        if repro:
            if repro.get("venue") == "local-sandbox":
                repro.pop("venue", None)
            if not repro.get("requires_datasets"):
                repro.pop("requires_datasets", None)
            if (repro.get("resources") is None
                    or ReproResources(**repro["resources"]).is_empty()):
                repro.pop("resources", None)
        # v1.6/v1.7 equivalence eliminations (walk model objects in lockstep
        # with their dumped copies — pydantic dumps None/empty defaults verbatim)
        for actor, a_dump in zip(self.authors, d["authors"]):
            if actor.principal is None:
                a_dump.pop("principal", None)
            if actor.generation is None:
                a_dump.pop("generation", None)
        for claim, c_dump in zip(self.claims, d["claims"]):
            if not claim.responsible:
                c_dump.pop("responsible", None)
            for metric, m_dump in zip(claim.metrics, c_dump["metrics"]):
                if isinstance(metric.environment, EnvironmentBlock) and metric.environment.is_empty():
                    m_dump["environment"] = {}
        for asset, a_dump in zip(self.assets, d["assets"]):
            if asset.run_record is None:
                a_dump.pop("run_record", None)
        if not d.get("supersedes"):
            d.pop("supersedes", None)          # absent/empty == not declared…
        # …but a DECLARED supersedes stays and changes the AID (content claim)
        if d.get("usage_policy") is None:
            d.pop("usage_policy", None)
        return d

    def eval_datasets(self) -> list[DatasetDeclaration]:
        return [d for d in self.datasets if d.role == "eval"]

    def all_metrics(self) -> list[MetricReport]:
        return [m for c in self.claims for m in c.metrics]

    def metric_index(self) -> dict[tuple[str, str], MetricReport]:
        return {(m.benchmark, m.metric): m for m in self.all_metrics()}

    def claim_by_id(self, cid: str) -> Claim | None:
        return next((c for c in self.claims if c.id == cid), None)

    def method_by_id(self, mid: str) -> MethodComponent | None:
        return next((m for m in self.methods if m.id == mid), None)

    def asset_by_id(self, aid_: str) -> Asset | None:
        return next((a for a in self.assets if a.id == aid_), None)

    def urn(self, anchor: str | None = None, key: str | None = None) -> str:
        return urn_for(self.aid, anchor, key)


__all__ = [
    "ARTIFACT_SCHEMA",
    "Actor",
    "Asset",
    "AssetType",
    "Artifact",
    "Claim",
    "ClaimType",
    "CONTRIBUTION_ROLES",
    "DataAccessAuth",
    "DatasetAvailability",
    "DatasetDeclaration",
    "DatasetManifest",
    "EnvironmentBlock",
    "EnvironmentHardware",
    "EnvironmentMeasurement",
    "EnvironmentSoftware",
    "EthicsStatement",
    "GenerationBlock",
    "MethodComponent",
    "MetricReport",
    "PrincipalRef",
    "ReproResources",
    "ReproSpec",
    "RunRecordDetail",
    "SemanticCitation",
    "UsagePolicy",
    "CitationRelation",
    "SoftwarePackage",
]
