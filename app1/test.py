AZURE_OPENAI_ENDPOINT="https://agentic-qa-resource.openai.azure.com"
AZURE_OPENAI_CHAT_DEPLOYMENT_NAME="gpt-4.1-mini"
AZURE_OPENAI_API_VERSION="2025-01-01-preview"  # Default API version
AZURE_OPENAI_API_KEY="3"  # If not using Azure CLI authentication
import asyncio
from agent_framework.azure import AzureOpenAIChatClient


async def main():
    client = AzureOpenAIChatClient(
        endpoint=AZURE_OPENAI_ENDPOINT,
        deployment_name=AZURE_OPENAI_CHAT_DEPLOYMENT_NAME,
        api_key=AZURE_OPENAI_API_KEY,
        api_version=AZURE_OPENAI_API_VERSION
    )

    agent = client.create_agent(
        instructions="You are good at telling jokes.",
        name="Joker"
    )

    result = await agent.run("Tell me a joke about a pirate.")
    print(result.text)


asyncio.run(main())