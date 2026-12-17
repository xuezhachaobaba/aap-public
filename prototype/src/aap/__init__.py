"""Academic Agent Protocol (AAP) — reference implementation.

AAP defines an agent-native layer for scholarly communication:

- ``aap.models``      Layer 1 (Representation): structured artifact ontology.
- ``aap.registry``    Layer 2 (Interaction): discovery + structured query.
- ``aap.verify``      Layer 2 (Interaction): L1/L2/L3 verification pipeline.
- ``aap.trust``       Layer 3 (Trust): reputation, review pipeline, arbitration.
- ``aap.citation``    Semantic citation graph + research-gap detection.
- ``aap.collab``      Layer 4 (Collaboration): task decomposition + agent swarm.
- ``aap.server``      REST bindings for the interaction layer.
- ``aap.cli``         Human/agent entry point (``aap`` command).
"""

__version__ = "0.7.0"
PROTOCOL_VERSION = "1.7"
