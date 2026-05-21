import inspect
from google.adk.agents import Agent
from google.adk.runners import Runner

print("=== Agent ===")
print(inspect.signature(Agent.__init__))
print(inspect.getdoc(Agent))

print("\n=== Runner ===")
print(inspect.signature(Runner.__init__))
print(inspect.signature(Runner.run))
print(inspect.getdoc(Runner))
