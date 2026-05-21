from google.adk.agents import Agent
from backend.tools import classify_complexity

complexity_agent = Agent(
    name="ComplexityAgent",
    description="Agent responsible for classifying the complexity of the service job.",
    instruction="Classify the requested service job as 'basic', 'intermediate', or 'complex' based on the description to determine the price multiplier.",
    tools=[classify_complexity]
)
