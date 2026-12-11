from agentic_pm.config import get_settings
from agentic_pm.llm import get_llm
from agentic_pm.tracing import get_langfuse_handler


def main() -> None:
    settings = get_settings()
    handler = get_langfuse_handler(
        user_id="sara", session_id="hello-session", tags=["hello", "sprint-1"]
    )
    llm = get_llm()
    answer = llm.invoke(
        "In one sentence, what is a user story?",
        config={"callbacks": [handler], "run_name": "hello_agent"},
    )
    print(f"provider={settings.llm_provider}")
    print(f"answer={answer.content}")
    print(f"usage={answer.usage_metadata}")
    handler.flush()


if __name__ == "__main__":
    main()
