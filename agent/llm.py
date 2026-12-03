from functools import lru_cache

from langchain_openai import AzureChatOpenAI

from agent import config

TEMPERATURE = 0


@lru_cache
def chat() -> AzureChatOpenAI:
    return AzureChatOpenAI(azure_endpoint=config.AOAI_ENDPOINT, api_key=config.AOAI_KEY,
                           api_version=config.AOAI_VERSION, azure_deployment=config.CHAT_DEPLOYMENT,
                           temperature=TEMPERATURE, max_tokens=800, max_retries=3)


def structured(schema, messages):
    res = chat().with_structured_output(schema, include_raw=True).invoke(messages)
    return res["parsed"], (res["raw"].usage_metadata or {}).get("total_tokens", 0)