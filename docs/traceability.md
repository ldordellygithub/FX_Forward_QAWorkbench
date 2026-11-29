# Matriz de trazabilidad

> Generado por `kspec trace` (`.kiro/tools/kiro_trace.py generate`) a partir de las specs y de las etiquetas de las pruebas. No lo edites a mano: CI falla si no coincide con lo generado.

Estado: ✅ prueba etiquetada y tareas hechas · 📝 verificación manual justificada y tareas hechas · ⚠️ falta la prueba o la tarea · ❌ sin prueba ni tarea hecha. Tareas: ✓ hecha · ○ pendiente.

## Resumen

| Fase | Spec | Estado | Criterios | Con prueba | Manuales | Sin verificar | Cobertura |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | [fase-1-dominio-y-persistencia](#fase-1-dominio-y-persistencia) | en curso | 37 | 19 | 0 | 18 | 51 % |

| Fase | Specs | Criterios verificados |
| --- | --- | --- |
| 1 | 1 | 19/37 (51 %) |

## fase-1-dominio-y-persistencia

[Requisitos](../.kiro/specs/fase-1-dominio-y-persistencia/requirements.md) · [Diseño](../.kiro/specs/fase-1-dominio-y-persistencia/design.md) · [Tareas](../.kiro/specs/fase-1-dominio-y-persistencia/tasks.md) · 19/37 criterios verificados (51 %) · en curso · tareas 9/30

| Requisito | Criterio | Componentes | Decisiones | Tareas | Pruebas | Estado |
| --- | --- | --- | --- | --- | --- | --- |
| **1** · immutable FX Forward domain models and repository protocols  | 1.1 | `src/fxqa/domain/models.py`, `src/fxqa/domain/ports.py` | D1, D3, D4, ADR 0002, ADR 0005 | 2 ✓, 2.1 ✓, 2.3 ✓ | `tests/unit/test_models_and_ports.py::test_domain_value_objects_and_exception_hierarchy`<br>`tests/unit/test_models_and_ports.py::test_fx_forward_trade_is_immutable_with_decimal_fields` | ✅ |
| 1 | 1.2 | `src/fxqa/domain/models.py`, `src/fxqa/domain/ports.py` | D1, D3, D4, ADR 0002, ADR 0005 | 2 ✓, 2.1 ✓, 2.3 ✓ | `tests/unit/test_models_and_ports.py::test_validation_execution_rejects_non_utc_executed_at`<br>`tests/unit/test_models_and_ports.py::test_validation_execution_stores_snapshot_and_enforces_utc` | ✅ |
| 1 | 1.3 | `src/fxqa/domain/models.py`, `src/fxqa/domain/ports.py` | D1, D3, D4, ADR 0002, ADR 0005 | 2 ✓, 2.1 ✓, 2.3 ✓ | `tests/unit/test_models_and_ports.py::test_validation_execution_allows_nullables_and_raw_input_when_invalid`<br>`tests/unit/test_models_and_ports.py::test_validation_execution_rejects_each_null_field_when_not_invalid` | ✅ |
| 1 | 1.4 | `src/fxqa/domain/models.py`, `src/fxqa/domain/ports.py` | D1, D3, D4, ADR 0002, ADR 0005 | 2 ✓, 2.1 ✓, 2.3 ✓ | `tests/unit/test_models_and_ports.py::test_qa_defect_is_immutable_with_execution_ids_tuple` | ✅ |
| 1 | 1.5 | `src/fxqa/domain/models.py`, `src/fxqa/domain/ports.py` | D1, D3, D4, ADR 0002, ADR 0005 | 2 ✓, 2.2 ✓, 2.3 ✓, 7 ○, 7.1 ○, 7.2 ○ | `tests/unit/test_models_and_ports.py::test_domain_package_modules_use_only_pure_stdlib_imports`<br>`tests/unit/test_models_and_ports.py::test_repository_protocols_structural_subtyping_and_domain_exports` | ⚠️ |
| **2** · contractual validation rules `BR-01` through `BR-07` enforce | 2.1 | `src/fxqa/domain/rules.py`, `src/fxqa/domain/models.py` | D1, D2, ADR 0003 | 3 ○, 3.1 ✓, 3.3 ○ | `tests/unit/test_rules.py::test_validate_trade_rejects_invalid_side_br07`<br>`tests/unit/test_rules.py::test_validate_trade_rejects_invalid_trade_id_br01` | ⚠️ |
| 2 | 2.2 | `src/fxqa/domain/rules.py`, `src/fxqa/domain/models.py` | D1, D2, ADR 0003 | 3 ○, 3.1 ✓, 3.3 ○ | `tests/unit/test_rules.py::test_validate_trade_rejects_identical_currencies_br02`<br>`tests/unit/test_rules.py::test_validate_trade_rejects_unsupported_currency_br03` | ⚠️ |
| 2 | 2.3 | `src/fxqa/domain/rules.py`, `src/fxqa/domain/models.py` | D1, D2, ADR 0003 | 3 ○, 3.1 ✓, 3.3 ○ | `tests/unit/test_rules.py::test_parse_decimal_input_rejects_invalid_inputs`<br>`tests/unit/test_rules.py::test_require_finite_decimal_rejects_non_decimal_and_non_finite`<br>`tests/unit/test_rules.py::test_validate_trade_rejects_invalid_base_notional_br04`<br>`tests/unit/test_rules.py::test_validate_trade_rejects_invalid_forward_rate_br05` | ⚠️ |
| 2 | 2.4 | `src/fxqa/domain/rules.py`, `src/fxqa/domain/models.py` | D1, D2, ADR 0003 | 3 ○, 3.1 ✓, 3.3 ○ | `tests/unit/test_rules.py::test_validate_trade_rejects_invalid_settlement_date_br06` | ⚠️ |
| 2 | 2.5 | `src/fxqa/domain/rules.py`, `src/fxqa/domain/models.py` | D1, D2, ADR 0003 | 3 ○, 3.1 ✓, 3.3 ○, 4 ○, 4.1 ○, 4.2 ○, 4.3 ○ | `tests/unit/test_rules.py::test_domain_constants_and_decimal_helpers_work_strictly`<br>`tests/unit/test_rules.py::test_validate_trade_approves_valid_contract_without_mutating_or_using_float` | ⚠️ |
| **3** · deterministic FX Forward cashflow calculation using `Decimal | 3.1 | `src/fxqa/domain/cashflow.py`, `src/fxqa/domain/rules.py`, `src/fxqa/domain/models.py` | D2, ADR 0003 | 4 ○, 4.1 ○, 4.2 ○, 4.3 ○ | — | ❌ |
| 3 | 3.2 | `src/fxqa/domain/cashflow.py`, `src/fxqa/domain/rules.py`, `src/fxqa/domain/models.py` | D2, ADR 0003 | 4 ○, 4.1 ○, 4.2 ○, 4.3 ○, 8* ○ | — | ❌ |
| 3 | 3.3 | `src/fxqa/domain/cashflow.py`, `src/fxqa/domain/rules.py`, `src/fxqa/domain/models.py` | D2, ADR 0003 | 4 ○, 4.1 ○, 4.2 ○, 4.4 ○ | — | ❌ |
| 3 | 3.4 | `src/fxqa/domain/cashflow.py`, `src/fxqa/domain/rules.py`, `src/fxqa/domain/models.py` | D2, ADR 0003 | 4 ○, 4.1 ○, 4.2 ○, 4.4 ○ | — | ❌ |
| 3 | 3.5 | `src/fxqa/domain/cashflow.py`, `src/fxqa/domain/rules.py`, `src/fxqa/domain/models.py` | D2, ADR 0003 | 4 ○, 4.1 ○, 4.2 ○ | — | ❌ |
| **4** · expected quote amounts compared against simulated system out | 4.1 | `src/fxqa/domain/rules.py`, `src/fxqa/domain/models.py` | D2, ADR 0003, ADR 0005 | 3 ○, 3.2 ✓, 3.3 ○ | `tests/unit/test_rules.py::test_evaluate_cashflow_comparison_invalid_inputs_return_invalid` | ⚠️ |
| 4 | 4.2 | `src/fxqa/domain/rules.py`, `src/fxqa/domain/models.py` | D2, ADR 0003, ADR 0005 | 3 ○, 3.2 ✓, 3.3 ○, 3.4 ○ | `tests/unit/test_rules.py::test_evaluate_cashflow_comparison_quantizes_and_computes_abs_difference` | ⚠️ |
| 4 | 4.3 | `src/fxqa/domain/rules.py`, `src/fxqa/domain/models.py` | D2, ADR 0003, ADR 0005 | 3 ○, 3.2 ✓, 3.3 ○, 3.4 ○ | `tests/unit/test_rules.py::test_evaluate_cashflow_comparison_within_or_equal_tolerance_returns_pass` | ⚠️ |
| 4 | 4.4 | `src/fxqa/domain/rules.py`, `src/fxqa/domain/models.py` | D2, ADR 0003, ADR 0005 | 3 ○, 3.2 ✓, 3.3 ○, 3.4 ○ | `tests/unit/test_rules.py::test_evaluate_cashflow_comparison_eur_usd_reference_scenario_returns_fail` | ⚠️ |
| 4 | 4.5 | `src/fxqa/domain/rules.py`, `src/fxqa/domain/models.py` | D2, ADR 0003, ADR 0005 | 3 ○, 3.2 ✓, 3.3 ○ | `tests/unit/test_rules.py`<br>`tests/unit/test_rules.py::test_classify_defect_severity_rejects_negative_expected` | ⚠️ |
| **5** · trades, executions, and defects persisted atomically in JSON | 5.1 | `src/fxqa/repositories/json_repository.py`, `src/fxqa/domain/models.py`, `src/fxqa/domain/rules.py` | D1, D3, D5, ADR 0004 | 6 ○, 6.1 ○, 6.3 ○ | — | ❌ |
| 5 | 5.2 | `src/fxqa/repositories/json_repository.py`, `src/fxqa/domain/models.py`, `src/fxqa/domain/rules.py` | D1, D3, D5, ADR 0004 | 6 ○, 6.1 ○, 6.3 ○ | — | ❌ |
| 5 | 5.3 | `src/fxqa/repositories/json_repository.py`, `src/fxqa/domain/models.py`, `src/fxqa/domain/rules.py` | D1, D3, D5, ADR 0004 | 6 ○, 6.1 ○, 6.2 ○, 6.3 ○, 6.4 ○, 6.6 ○, 8* ○ | — | ❌ |
| 5 | 5.4 | `src/fxqa/repositories/json_repository.py`, `src/fxqa/domain/models.py`, `src/fxqa/domain/rules.py` | D1, D3, D5, ADR 0004 | 6 ○, 6.1 ○, 6.6 ○, 7 ○, 7.2 ○ | — | ❌ |
| 5 | 5.5 | `src/fxqa/repositories/json_repository.py`, `src/fxqa/domain/models.py`, `src/fxqa/domain/rules.py` | D1, D3, D5, ADR 0004 | 6 ○, 6.2 ○, 6.3 ○ | — | ❌ |
| **6** · executions stored append-only and defects persisted with ful | 6.1 | `src/fxqa/repositories/json_repository.py`, `src/fxqa/domain/models.py`, `src/fxqa/domain/ports.py` | D3, D4, D5, ADR 0004, ADR 0005, ADR 0006 | 6 ○, 6.2 ○, 6.3 ○, 6.5 ○ | — | ❌ |
| 6 | 6.2 | `src/fxqa/repositories/json_repository.py`, `src/fxqa/domain/models.py`, `src/fxqa/domain/ports.py` | D3, D4, D5, ADR 0004, ADR 0005, ADR 0006 | 6 ○, 6.2 ○, 6.3 ○, 6.5 ○ | — | ❌ |
| 6 | 6.3 | `src/fxqa/repositories/json_repository.py`, `src/fxqa/domain/models.py`, `src/fxqa/domain/ports.py` | D3, D4, D5, ADR 0004, ADR 0005, ADR 0006 | 6 ○, 6.2 ○, 6.3 ○, 6.4 ○ | — | ❌ |
| 6 | 6.4 | `src/fxqa/repositories/json_repository.py`, `src/fxqa/domain/models.py`, `src/fxqa/domain/ports.py` | D3, D4, D5, ADR 0004, ADR 0005, ADR 0006 | 6 ○, 6.2 ○, 6.3 ○, 6.4 ○ | — | ❌ |
| **7** · minimal project dependencies and strict Pytest marker config | 7.1 | `requirements.txt`, `pytest.ini`, `tests/unit/`, `tests/integration/` | ADR 0001, ADR 0002 | 1 ✓, 1.1 ✓ | `tests/unit/test_project_config.py::test_quality_tools_ruff_and_mypy_are_available_in_active_env`<br>`tests/unit/test_project_config.py::test_requirements_txt_contains_only_approved_mvp_dependencies` | ✅ |
| 7 | 7.2 | `requirements.txt`, `pytest.ini`, `tests/unit/`, `tests/integration/` | ADR 0001, ADR 0002 | 1 ✓, 1.2 ✓ | `tests/unit/test_project_config.py::test_base_packages_are_importable_from_src_pythonpath`<br>`tests/unit/test_project_config.py::test_pytest_ini_configures_strict_markers_and_req_marker` | ✅ |
| 7 | 7.3 | `requirements.txt`, `pytest.ini`, `tests/unit/`, `tests/integration/` | ADR 0001, ADR 0002 | 6 ○, 6.3 ○, 6.4 ○, 6.5 ○, 6.6 ○ | — | ❌ |
| 7 | 7.4 | `requirements.txt`, `pytest.ini`, `tests/unit/`, `tests/integration/` | ADR 0001, ADR 0002 | 7 ○, 7.2 ○ | — | ❌ |
| **NFR** · No funcionales | NFR-1 | `tests/unit/`, `tests/integration/`, `pytest.ini` | ADR 0002 | 2 ✓, 2.3 ✓, 3 ○, 3.3 ○, 4 ○, 4.2 ○, 6 ○, 6.3 ○ | `tests/unit/test_models_and_ports.py::test_domain_package_modules_use_only_pure_stdlib_imports`<br>`tests/unit/test_models_and_ports.py::test_domain_value_objects_and_exception_hierarchy`<br>`tests/unit/test_models_and_ports.py::test_fx_forward_trade_is_immutable_with_decimal_fields`<br>`tests/unit/test_models_and_ports.py::test_qa_defect_is_immutable_with_execution_ids_tuple`<br>`tests/unit/test_models_and_ports.py::test_repository_protocols_structural_subtyping_and_domain_exports`<br>`tests/unit/test_models_and_ports.py::test_validation_execution_allows_nullables_and_raw_input_when_invalid`<br>`tests/unit/test_models_and_ports.py::test_validation_execution_rejects_each_null_field_when_not_invalid`<br>`tests/unit/test_models_and_ports.py::test_validation_execution_stores_snapshot_and_enforces_utc` | ⚠️ |
| NFR | NFR-2 | `src/fxqa/domain/cashflow.py`, `src/fxqa/domain/rules.py`, `src/fxqa/repositories/json_repository.py` | D2, D5, ADR 0004 | 4 ○, 4.2 ○, 6 ○, 6.3 ○, 8* ○ | — | ❌ |
| NFR | NFR-3 | `src/fxqa/domain/`, `src/fxqa/repositories/`, `tests/unit/test_models_and_ports.py` | D1, D3, ADR 0002 | 1 ✓, 1.1 ✓, 1.2 ✓, 2 ✓, 2.1 ✓, 2.2 ✓, 2.3 ✓, 3 ○, 3.1 ✓, 3.2 ✓, 4 ○, 4.1 ○, 6 ○, 6.1 ○, 6.2 ○, 7 ○, 7.1 ○, 7.2 ○ | `tests/unit/test_models_and_ports.py::test_domain_package_modules_use_only_pure_stdlib_imports`<br>`tests/unit/test_project_config.py::test_base_packages_are_importable_from_src_pythonpath`<br>`tests/unit/test_project_config.py::test_quality_tools_ruff_and_mypy_are_available_in_active_env` | ⚠️ |
| NFR | NFR-4 | `src/fxqa/repositories/json_repository.py` | D5, ADR 0004, ADR 0006 | 6 ○, 6.1 ○, 6.3 ○ | — | ❌ |

## Pruebas huérfanas

Etiquetas y verificaciones manuales que no apuntan a un criterio existente. Siempre bloquean: corrige la etiqueta o el criterio.

Ninguna.
