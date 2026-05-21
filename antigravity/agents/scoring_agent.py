from google.adk.agents import Agent
from backend.tools import score_providers

scoring_agent = Agent(
    name="ScoringAgent",
    description="Agent responsible for scoring and ranking service providers based on an 8-factor system.",
    instruction="Take the list of found providers and score them based on distance, rating, availability, skill match, cancellation rate, etc. Return the top 3 providers.",
    tools=[score_providers]
)
