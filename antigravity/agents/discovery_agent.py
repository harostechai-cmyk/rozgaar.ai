from google.adk.agents import Agent
from backend.tools import find_providers

discovery_agent = Agent(
    name="DiscoveryAgent",
    description="Agent responsible for finding available providers in the user's area.",
    instruction="Search the database for service providers matching the requested service type, area, and time slot. Return a list of available providers.",
    tools=[find_providers]
)
