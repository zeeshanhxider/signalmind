# Course concepts → where they are in the code

| Concept (SE-314) | Where | What to show |
|---|---|---|
| Specifications (pre/postconditions) | every public function: docstrings with **Requires / Effects / Args / Returns / Raises**, e.g. `CityGrid.apply_command`, `load_policy`, `find_route` | Declarative specs; `ruff` rule D1 enforces that every public item has a docstring |
| Javadoc equivalent | docstrings + full type hints + `pdoc signalmind -o docs/api` | Browse `docs/api/index.html` |
| Static checking | `mypy --strict signalmind` (vendor and ANTLR output excluded) | Passes on every commit |
| Immutability | `signalmind/model/*` (frozen, slotted dataclasses), `RoadGraph`, AST, `NetworkSnapshot` | `FrozenInstanceError` tests; `MappingProxyType` over copies |
| Defensive copying | `model/_checks.py` (lists and numpy arrays → tuples), `RoadGraph.__post_init__`, `CityGrid.states()` | Mutating the caller's list afterwards does not change the record (`test_list_arguments_are_copied_into_tuples`) |
| ADTs: AF, RI, `_check_rep` | `adt/intersection_state.py`, `adt/city_grid.py` | AF and RI in the class docstrings; one `assert` per RI clause; `_check_rep()` at the start and end of every public method; never run with `-O` (guarded) |
| No rep exposure | `CityGrid` getters return `IntersectionSnapshot`s and read-only copies | `test_snapshots_cannot_change_the_grid` |
| Algebraic data types + `match` | `model/commands.py` (`Command` union, `describe_command` ending in `assert_never`), DSL `Condition`/`Expr`, `CityGrid.apply_command`, simulator `_apply_commands` | mypy reports a forgotten case |
| Recursion with termination proof | `routing/emv_router.py` `_search` | Base cases and termination argument in the docstring; equal cost to Dijkstra on 200 random graphs |
| Grammars and parsing | `grammar/TriggerPolicy.g4`, ANTLR output, `dsl/ast_builder.py` (visitor), `dsl/policy_loader.py` | Precedence by alternative order; errors collected, never raised |
| Testing strategy | every `tests/test_*.py` docstring says Blackbox/Whitebox and lists partitions and boundaries; tests committed before code | e.g. phase −1/0/last/last+1; `>` vs `>=` at the threshold |
| Concurrency: message passing | `runtime/buses.py` (`EventBus`, `CommandBus`) | Immutable messages; closable EventBus |
| Concurrency: shared memory + locks | `CityGrid` (monitor), `SharedEventLog`, `LockedCounter`, `CooldownTracker`, `EngineRef`, `MplightPolicy` | `docs/THREAD_SAFETY.md` |
| Thread confinement | `sim/simulation.py`: SUMO is used only inside the simulator thread | `sumo_thread_ids == {simulator thread}` in the integration test |
| Race conditions and their fixes | `tests/test_concurrency.py` | Lost updates; check-then-act; ambulance always wins |
| Interfaces / strategy | `Agent`, `PhasePolicy`, `BaselineController` protocols | Fakes in the tests (`FakePolicy`, `FakeSimulation`) |
| Reuse with attribution | `vendor/resco/` (unmodified, hash manifest), `signalmind/resco_bridge.py` | `docs/PAPERS.md` |
