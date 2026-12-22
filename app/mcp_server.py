"""Share the read-only tools with other AI apps through MCP. Run: python -m app.mcp_server"""

from datetime import date

from mcp.server.mcpserver import MCPServer

from app.ingest import load_corpus
from app.rules import load_rules
from app.search import LawSearch
from app.tools import CalculateDeadline, EvidenceChecklist, FindAuthority, SearchLaw, Toolbox, Topic

server = MCPServer("solvemycase")
_corpus = load_corpus()
_engine, _rules = LawSearch(_corpus), load_rules(_corpus)


@server.tool()
def search_law(query: str, incident_date: date | None = None) -> str:
    """Search checked Indian laws on violence against women, as they stood on the incident date."""
    return Toolbox(_engine, _rules, incident_date).search_law(SearchLaw(query=query))


@server.tool()
def calculate_deadline(deadline_id: str, start_date: date | None = None) -> str:
    """Time limits: posh_complaint, posh_appeal, dv_appeal or offence_up_to_3_years."""
    return Toolbox(_engine, _rules).calculate_deadline(CalculateDeadline(deadline_id=deadline_id, start_date=start_date))


@server.tool()
def find_authority(topic: Topic) -> str:
    """Where to go for help with a topic."""
    return Toolbox(_engine, _rules).find_authority(FindAuthority(topic=topic))


@server.tool()
def evidence_checklist(topic: Topic) -> str:
    """What to save as evidence for a topic."""
    return Toolbox(_engine, _rules).evidence_checklist(EvidenceChecklist(topic=topic))


if __name__ == "__main__":
    server.run()
