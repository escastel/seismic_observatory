# Specification Quality Checklist: Cuadro de mando publicable: cuaderno ejecutable en Colab y panel interactivo sobre una instantánea de datos

**Purpose**: Validate specification completeness and quality before proceeding to planning
**Created**: 2026-12-02
**Feature**: [spec.md](../spec.md)

## Content Quality

- [x] No implementation details (languages, frameworks, APIs)
- [x] Focused on user value and business needs
- [x] Written for non-technical stakeholders
- [x] All mandatory sections completed

## Requirement Completeness

- [x] No [NEEDS CLARIFICATION] markers remain
- [x] Requirements are testable and unambiguous
- [x] Success criteria are measurable
- [x] Success criteria are technology-agnostic (no implementation details)
- [x] All acceptance scenarios are defined
- [x] Edge cases are identified
- [x] Scope is clearly bounded
- [x] Dependencies and assumptions identified

## Feature Readiness

- [x] All functional requirements have clear acceptance criteria
- [x] User scenarios cover primary flows
- [x] Feature meets measurable outcomes defined in Success Criteria
- [x] No implementation details leak into specification

## Notes

- Se nombran Colab, Streamlit y el fichero único de consultas porque son **decisiones de la autora** y de la 017, no detalles de implementación. No se nombran el formato de la instantánea, el motor SQL ni el alojamiento de la instantánea: son decisiones del plan.
- Cero marcadores de aclaración: las decisiones se tomaron con la autora antes de la spec (memoria `spec-018-colab-streamlit-plan`), incluida la que más pesaba (la misma instantánea para Colab y el panel). El alojamiento del panel queda como supuesto con valor por defecto (servicio gestionado gratuito), que es lo que obliga a la enmienda 2.3.0.
- Dos precisiones que no estaban en el encargo y que la spec añade a propósito: (1) con magnitud mínima menor de 4 no hay comparación con 2025, porque el histórico se cargó solo con M ≥ 4; (2) con ventanas de más de un día se compara media diaria con media diaria.
- Puntos que el plan debe cerrar con medición o decisión y no con criterio: el motor SQL sobre la instantánea y cómo se fija la hora de referencia sin duplicar consultas (riesgo principal: `dashboard.sql` usa `now()` y funciones propias de PostgreSQL), el alojamiento público de la instantánea, y el tiempo real de cada interacción del panel (SC-008).
- La enmienda 2.3.0 necesita la **aprobación explícita de la responsable** antes de cualquier despliegue público (FR-027, SC-010); la spec la describe, no la aplica.
- **2026-12-02 (ampliación)**: a petición de la autora se añadieron el desglose por clic y el control temporal (historia 5, FR-021 a FR-026, SC-011 a SC-013). El mapa de eventos y la tabla consultable se dejaron fuera. Se renumeraron las historias 5 y 6 (ahora 6 y 7) y los requisitos desde FR-021 (+6) con todas sus referencias.
- Precisión añadida por una medición: el control temporal choca con la cobertura de datos (antes del 2026-11-14 la instantánea solo tiene en la práctica M ≥ 4), y la spec lo exige declarado (FR-025) en lugar de dejar que parezca una caída de la actividad.
- **2026-12-02 (correcciones del plan)**: el prototipo del plan encontró dos errores de la spec y se corrigieron: (1) la comparación con 2025 NO pasa a «no disponible» con magnitud mínima menor de 4: conserva su umbral propio de M ≥ 4 como en la 017, y solo es ND cuando la selección no deja eventos de referencia (FR-017, FR-023, SC-006); (2) cada reparto no aplica el filtro de su propia dimensión (FR-018, FR-022, SC-005, SC-011), porque con una sola barra visible tras un clic no se podría cambiar de selección. El final por omisión de las ventanas de 7 y 30 días es el último día UTC completo (FR-024).
- **2026-12-02 (análisis de coherencia)**: `speckit-analyze` encontró una incidencia crítica y 14 menores, ya corregidas: el panel debe llevar el aviso del principio VII (periodo incompleto y no es predicción), añadido a FR-013 y FR-015; SC-008 pasa a ser el arranque en frío del panel (antes duplicaba SC-012). El resto afecta a plan, contratos y tareas.
