from google.adk.agents import Agent
from backend.tools import parse_intent

intent_agent = Agent(
    name="IntentAgent",
    description="Agent responsible for parsing the natural-language service request from the user.",
    instruction="Extract the service requested, the area/location, and the desired time slot from the user's message. Also detect language, urgency, and budget sensitivity.",
    tools=[parse_intent]
)
