"""Agent conversation loop: LLM <-> tools until final text."""

from __future__ import annotations

from agent.chat_completion_helpers import build_assistant_message
from agent.context_builder import build_messages_for_model
from agent.memory_manager import MemoryManager
from agent.session_store import SessionStore
from agent.tool_executor import ToolExecutor
from agent.transports.base import ChatTransport, TokenCallback
from config import FALLBACK_SYSTEM_MESSAGE, AgentConfig, DEFAULT_CONFIG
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
        memory_manager: MemoryManager | None = None,
    ) -> None:
        self._transport = transport
        self._config = config or DEFAULT_CONFIG
        self._registry = registry
        system_message = self._config.system_message or FALLBACK_SYSTEM_MESSAGE
        self._session = session or SessionStore(system_message)
        self._memory_manager = memory_manager
        self._tools = get_definitions(registry)
        self._executor = ToolExecutor(registry, allowed_names=registry.names)
        self._context_window = self._config.context_window_messages
        self._context_summary_after = self._config.context_summary_after

    def _model_view(self) -> list[dict]:
        if self._context_window <= 0:
            return self._session.messages
        return build_messages_for_model(
            self._session.messages,
            window_size=self._context_window,
            summary_after=self._context_summary_after,
        ).messages

    @property
    def messages(self) -> list[dict]:
        return self._session.messages

    def run_turn(
        self,
        user_message: str,
        *,
        verbose: bool = True,
        stream: bool = False,
        on_token: TokenCallback | None = None,
    ) -> str:
        """One user turn: may involve multiple LLM + tool steps."""
        self._session.append_user(user_message)

        for step in range(1, self._config.max_iterations + 1):
            model_view = self._model_view()
            if stream and on_token is not None:
                assistant = self._transport.stream_complete(
                    model_view,
                    self._tools,
                    on_token,
                )
            else:
                assistant = self._transport.complete(model_view, self._tools)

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
            self._persist_session()
            return final

        result = f"(stopped: exceeded max_iterations={self._config.max_iterations})"
        self._persist_session()
        return result

    def _persist_session(self) -> None:
        if self._memory_manager is not None:
            self._memory_manager.save_session(self._session.messages)
