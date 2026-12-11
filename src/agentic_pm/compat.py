"""Compatibility shim.

The Langfuse SDK v2 imports legacy `langchain.*` modules that langchain 1.x
moved to `langchain_core`. We register them before importing the handler.
Needed because the self-hosted Langfuse server is v2 (v3 is too heavy for
our RAM budget) while deepagents requires langchain 1.x.
"""

import sys
import types


def _register(name: str, **attrs: object) -> types.ModuleType:
    module = types.ModuleType(name)
    module.__dict__.update(attrs)
    sys.modules[name] = module
    return module


def install() -> None:
    if "langchain.callbacks.base" in sys.modules:
        return

    import langchain
    import langchain_core.agents as agents
    import langchain_core.callbacks.base as cb_base
    import langchain_core.documents as documents

    callbacks = _register("langchain.callbacks")
    callbacks.base = _register(
        "langchain.callbacks.base", BaseCallbackHandler=cb_base.BaseCallbackHandler
    )
    schema = _register("langchain.schema")
    schema.agent = _register(
        "langchain.schema.agent",
        AgentAction=agents.AgentAction,
        AgentFinish=agents.AgentFinish,
    )
    schema.document = _register("langchain.schema.document", Document=documents.Document)
    langchain.callbacks = callbacks
    langchain.schema = schema
