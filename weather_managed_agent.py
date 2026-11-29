import os
import anthropic
from dotenv import load_dotenv

load_dotenv(".env.local")  # loads ANTHROPIC_API_KEY

client = anthropic.Anthropic()

# Which place do we want the weather for? Change this freely.
LOCATION = os.getenv("WEATHER_LOCATION", "Paris, France")

# 1. The agent: it runs on Anthropic's infrastructure and is handed a
#    toolset (bash / code execution / web access) via agent_toolset_20260401,
#    so it can look up *live* weather instead of us hard-coding it.
agent = client.beta.agents.create(
    name="Weather Reporter",
    model="claude-opus-5",
    system=(
        "You are a weather assistant. Use your tools to look up real, "
        "current data from the web. Always report: (1) the current weather "
        "(temperature, condition) and (2) a forecast for the next three days "
        "(date, high/low temperature, condition). Keep the answer concise."
    ),
    tools=[{"type": "agent_toolset_20260401", "default_config": {"enabled": True}}],
)

# 2. The environment: a cloud sandbox with network access so the agent can
#    reach a weather source.
environment = client.beta.environments.create(
    name="weather-env",
    config={
        "type": "cloud",
        # "limited" networking blocks everything unless the host is allow-listed,
        # so name the weather sources the agent is allowed to reach.
        "networking": {
            "type": "limited",
            "allowed_hosts": [
                "api.open-meteo.com",
                "geocoding-api.open-meteo.com",
                "wttr.in",
            ],
        },
    },
)

# 3. The session ties an agent to an environment.
session = client.beta.sessions.create(
    agent=agent.id,
    environment_id=environment.id,
    title="Weather + 3-day forecast demo",
)

# 4. Open the event stream, send the kickoff message, then just consume events.
with client.beta.sessions.events.stream(session_id=session.id) as stream:
    client.beta.sessions.events.send(
        session_id=session.id,
        events=[
            {
                "type": "user.message",
                "content": [
                    {
                        "type": "text",
                        "text": (
                            f"What is the current weather in {LOCATION}, and what "
                            "is the forecast for the next three days?"
                        ),
                    }
                ],
            }
        ],
    )

    for event in stream:
        if event.type == "agent.message":
            for block in event.content:
                if block.type == "text":
                    print(block.text, end="", flush=True)
        elif event.type == "agent.tool_use":
            print(f"\n[tool] {event.name}")
        elif event.type == "session.status_idle":
            print("\n--- Agent done ---")
            break
