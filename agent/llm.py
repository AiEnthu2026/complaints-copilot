from functools import lru_cache

from azure.identity import DefaultAzureCredential, get_bearer_token_provider
from langchain_openai import AzureChatOpenAI

from agent import config, usage

TEMPERATURE = 0


@lru_cache
def _token_provider():
    return get_bearer_token_provider(DefaultAzureCredential(), "https://cognitiveservices.azure.com/.default")


def auth_kwargs() -> dict:
    if config.AOAI_KEY:
        return {"api_key": config.AOAI_KEY}
    return {"azure_ad_token_provider": _token_provider()}


@lru_cache
def chat() -> AzureChatOpenAI:
    return AzureChatOpenAI(azure_endpoint=config.AOAI_ENDPOINT, api_version=config.AOAI_VERSION,
                           azure_deployment=config.CHAT_DEPLOYMENT, temperature=TEMPERATURE,
                           max_tokens=800, max_retries=3, **auth_kwargs())


def structured(schema, messages):
    res = chat().with_structured_output(schema, include_raw=True).invoke(messages)
    tokens = (res["raw"].usage_metadata or {}).get("total_tokens", 0)
    usage.record(tokens)
    return res["parsed"], tokens


def call_with_tools(messages, tools, tool_choice=None):
    msg = chat().bind_tools(tools, tool_choice=tool_choice).invoke(messages)
    tokens = (msg.usage_metadata or {}).get("total_tokens", 0)
    usage.record(tokens)
    return msg, tokens