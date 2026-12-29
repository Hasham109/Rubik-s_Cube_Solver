"""LIFO stack-based Undo/Redo history for Pocket Cube states and moves."""

from __future__ import annotations

from dataclasses import dataclass

from pocket_cube.moves import Move, apply_move
from pocket_cube.state import CubeState, solved_state


@dataclass(frozen=True)
class HistoryEntry:
    """One reversible cube transition stored on the Undo/Redo stacks."""

    previous_state: CubeState
    next_state: CubeState
    move: Move | None = None
    description: str = ""


class CubeHistory:
    """Manages undo and redo stacks for cube moves and sticker edits."""

    def __init__(self, initial_state: CubeState | None = None) -> None:
        self._current_state: CubeState = (
            solved_state() if initial_state is None else initial_state
        )
        self._undo_stack: list[HistoryEntry] = []
        self._redo_stack: list[HistoryEntry] = []

    @property
    def current_state(self) -> CubeState:
        """Return the current cube state."""
        return self._current_state

    @property
    def can_undo(self) -> bool:
        """Return True if at least one transition can be undone."""
        return bool(self._undo_stack)

    @property
    def can_redo(self) -> bool:
        """Return True if at least one undone transition can be redone."""
        return bool(self._redo_stack)

    @property
    def undo_count(self) -> int:
        """Return the number of entries on the undo stack."""
        return len(self._undo_stack)

    @property
    def redo_count(self) -> int:
        """Return the number of entries on the redo stack."""
        return len(self._redo_stack)

    @property
    def move_history(self) -> tuple[Move, ...]:
        """Return the sequence of recorded moves currently on the undo stack."""
        return tuple(entry.move for entry in self._undo_stack if entry.move is not None)

    def apply(self, move: Move) -> CubeState:
        """Apply a primitive move, push it onto the undo stack, and clear redo."""
        next_state = apply_move(self._current_state, move)
        self._undo_stack.append(
            HistoryEntry(
                previous_state=self._current_state,
                next_state=next_state,
                move=move,
                description=f"Move {move}",
            )
        )
        self._redo_stack.clear()
        self._current_state = next_state
        return next_state

    def record_edit(
        self,
        new_state: CubeState,
        description: str = "Edit stickers",
    ) -> CubeState:
        """Record a non-move state change (e.g. sticker paint) onto the undo stack."""
        if new_state == self._current_state:
            return self._current_state
        self._undo_stack.append(
            HistoryEntry(
                previous_state=self._current_state,
                next_state=new_state,
                move=None,
                description=description,
            )
        )
        self._redo_stack.clear()
        self._current_state = new_state
        return new_state

    def undo(self) -> HistoryEntry:
        """Pop the most recent transition from undo, push to redo, and restore state."""
        if not self._undo_stack:
            raise IndexError("Nothing to undo.")
        entry = self._undo_stack.pop()
        self._redo_stack.append(entry)
        self._current_state = entry.previous_state
        return entry

    def redo(self) -> HistoryEntry:
        """Pop the most recently undone transition from redo and re-apply it."""
        if not self._redo_stack:
            raise IndexError("Nothing to redo.")
        entry = self._redo_stack.pop()
        self._undo_stack.append(entry)
        self._current_state = entry.next_state
        return entry

    def reset(self, state: CubeState | None = None) -> CubeState:
        """Clear both undo and redo stacks and set the current cube state."""
        self._undo_stack.clear()
        self._redo_stack.clear()
        self._current_state = solved_state() if state is None else state
        return self._current_state
