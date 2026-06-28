"""Agent conversation loop: LLM <-> tools until final text."""

from __future__ import annotations

# 回复格式
from agent.chat_completion_helpers import build_assistant_message
from agent.session_store import SessionStore
from agent.tool_executor import ToolExecutor
from agent.transports.base import ChatTransport
from config import AgentConfig, DEFAULT_CONFIG
from model_tools import get_definitions
from tools.registry import ToolRegistry


class Agent:
    """Minimal synchronous agent: LLM -> tools -> LLM until final text."""

    def __init__(
        self,
        transport: ChatTransport,
        registry: ToolRegistry,
        config: AgentConfig | None = None,
        session: SessionStore | None = None,
    ) -> None:
        self._transport = transport
        self._config = config or DEFAULT_CONFIG
        self._registry = registry
        self._session = session or SessionStore(self._config.system_message)
        self._tools = get_definitions(registry)
        self._executor = ToolExecutor(registry, allowed_names=registry.names)

    @property
    def messages(self) -> list[dict]:
        return self._session.messages

    def run_turn(self, user_message: str, *, verbose: bool = True) -> str:
        """One user turn: may involve multiple LLM + tool steps."""
        self._session.append_user(user_message)

        for step in range(1, self._config.max_iterations + 1):
            assistant = self._transport.complete(self._session.messages, self._tools)

            if assistant.tool_calls:
                self._session.append(build_assistant_message(assistant))
                for tool_msg in self._executor.execute(assistant.tool_calls):
                    self._session.append(tool_msg)

                if verbose:
                    print(
                        f"  [step {step}] executed {len(assistant.tool_calls)} tool call(s)"
                    )
                continue

            final = (assistant.content or "").strip()
            if not final:
                final = "(empty model response)"
            self._session.append_assistant(final)
            return final

        return f"(stopped: exceeded max_iterations={self._config.max_iterations})"
