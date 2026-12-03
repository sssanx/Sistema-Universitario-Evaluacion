import { useState } from "react";
import { api } from "../../shared/api";
import {
  Field,
  Modal,
  BusyButton,
  useAsync,
} from "../../shared/ui";
import {
  LoadState,
  MutationState,
  useMutation,
} from "../../shared/Work";

const BASE = "/evaluacion-docente";
const CATEGORY_LABELS = {
  oportunidad: "Área de oportunidad",
  satisfactorio: "Resultado satisfactorio",
  fortaleza: "Fortaleza",
};

export default function PerformanceRanges({
  period,
  onClose,
  onSaved,
}) {
  const state = useAsync(
    () => api(`${BASE}/periodos/${period.id}/rangos`),
    [period.id],
  );

  const mutation = useMutation();

  return (
    <Modal
      title="Rangos de desempeño"
      onClose={() => {
        if (!mutation.busy) onClose();
      }}
    >
      <LoadState state={state}>
        {state.data && (
          <RangeEditor
            key={`${period.id}-${state.data.version}`}
            period={period}
            configuration={state.data}
            mutation={mutation}
            onClose={onClose}
            onSaved={onSaved}
          />
        )}
      </LoadState>
    </Modal>
  );
}

function RangeEditor({
  period,
  configuration,
  mutation,
  onClose,
  onSaved,
}) {
  const minimum = configuration.scale_minimum;
  const maximum = configuration.scale_maximum;
  const hasRanges = Boolean(
    configuration.ranges?.length
  );

  const lateConfiguration =
    configuration.status !== "borrador" && !hasRanges;

  const lockedRanges = configuration.status !== "borrador" && hasRanges;
  const categoryCompletion = lockedRanges && configuration.ranges.some(
    (range) => !range.category
  );
  const readOnly = lockedRanges && !categoryCompletion;

  const [ranges, setRanges] = useState(() =>
    configuration.ranges?.length
      ? configuration.ranges.map((range) => ({
          ...range,
          category: range.category || "",
        }))
      : readOnly
        ? []
        : [
            {
              label: "",
              minimum,
              color: "#751335",
              category: "",
            },
          ],
  );

  const [validationError, setValidationError] =
    useState("");

  function updateRange(index, field, value) {
    setValidationError("");

    setRanges((previous) =>
      previous.map((range, current) =>
        current === index
          ? { ...range, [field]: value }
          : range,
      ),
    );
  }

  function addRange() {
    if (lockedRanges || ranges.length >= 10) return;

    setValidationError("");

    setRanges((previous) => [
      ...previous,
      {
        label: "",
        minimum: "",
        color: "#751335",
              category: "",
      },
    ]);
  }

  function removeRange(index) {
    if (lockedRanges || ranges.length <= 1) return;

    setValidationError("");

    setRanges((previous) =>
      previous.filter(
        (_, current) => current !== index,
      ),
    );
  }

  function exampleRanges() {
    if (lockedRanges) return;
    const distance = maximum - minimum;

    setValidationError("");

    setRanges([
      {
        label: "Insuficiente",
        minimum,
        color: "#DC2626",
        category: "oportunidad",
      },
      {
        label: "Necesita mejorar",
        minimum: Number(
          (minimum + distance * 0.25).toFixed(2),
        ),
        color: "#EA580C",
        category: "oportunidad",
      },
      {
        label: "Satisfactorio",
        minimum: Number(
          (minimum + distance * 0.5).toFixed(2),
        ),
        color: "#CA8A04",
        category: "satisfactorio",
      },
      {
        label: "Bueno",
        minimum: Number(
          (minimum + distance * 0.75).toFixed(2),
        ),
        color: "#65A30D",
        category: "fortaleza",
      },
      {
        label: "Excelente",
        minimum: Number(
          (minimum + distance * 0.875).toFixed(2),
        ),
        color: "#15803D",
        category: "fortaleza",
      },
    ]);
  }

  async function submit(e) {
    e.preventDefault();

    if (readOnly || mutation.busy) return;

    setValidationError("");

    if (
      ranges.some(
        (range) =>
          String(range.minimum).trim() === "",
      )
    ) {
      setValidationError(
        "Completa todos los límites de calificación.",
      );
      return;
    }

    const values = ranges
      .map((range) => ({
        label: range.label.trim(),
        minimum: Number(range.minimum),
        color: range.color,
        category: range.category,
      }))
      .sort((a, b) => a.minimum - b.minimum);

    if (values.some((range) => !Object.hasOwn(CATEGORY_LABELS, range.category))) {
      setValidationError("Selecciona el tipo de resultado de cada nivel.");
      return;
    }
    if (values.some((range) => range.label.length < 2)) {
      setValidationError(
        "Escribe un nombre válido para cada nivel.",
      );
      return;
    }

    if (
      values.some(
        (range) =>
          !Number.isFinite(range.minimum) ||
          range.minimum < minimum ||
          range.minimum > maximum,
      )
    ) {
      setValidationError(
        "Los límites deben respetar la escala del cuestionario.",
      );
      return;
    }

    if (values[0].minimum !== minimum) {
      setValidationError(
        `El primer rango debe comenzar en ${minimum}.`,
      );
      return;
    }

    if (
      new Set(values.map((range) => range.minimum))
        .size !== values.length
    ) {
      setValidationError(
        "No pueden existir límites duplicados.",
      );
      return;
    }

    if (
      new Set(
        values.map((range) =>
          range.label.toLocaleLowerCase("es"),
        ),
      ).size !== values.length
    ) {
      setValidationError(
        "No pueden existir nombres duplicados.",
      );
      return;
    }

        if (
      lateConfiguration &&
      !window.confirm(
        "¿Confirmas que estos rangos fueron aprobados por Dirección Académica? " +
        "Se aplicarán a las evaluaciones existentes y no podrán modificarse posteriormente."
      )
    ) {
      return;
    }

    if (categoryCompletion && !window.confirm(
      "¿Confirmas las categorías aprobadas por Dirección Académica? No podrán modificarse después de guardarlas."
    )) return;

    const saved = await mutation.run(
      async () => {
        await api(
          `${BASE}/periodos/${period.id}/rangos`,
          {
            method: "PUT",
            body: {
              version: configuration.version,
              ranges: values,
            },
          },
        );
      },
      "Rangos guardados correctamente.",
    );

    if (saved) {
      await onSaved();
    }
  }

  const preview = ranges
    .filter(
      (range) =>
        String(range.minimum).trim() !== "" &&
        Number.isFinite(Number(range.minimum)) &&
        Number(range.minimum) >= minimum &&
        Number(range.minimum) <= maximum,
    )
    .map((range) => ({
      ...range,
      minimum: Number(range.minimum),
    }))
    .sort((a, b) => a.minimum - b.minimum);

  return (
    <form onSubmit={submit}>
      <MutationState state={mutation} />

      <h3>{period.title}</h3>

      <p className="work-help">
        Escala del cuestionario: {minimum} a {maximum}.
      </p>

      <p className="work-help">
        Cada nivel comienza en la calificación indicada
        y termina antes del siguiente límite.
      </p>

            {readOnly && (
        <p className="work-note">
          Los rangos de desempeño están protegidos
          y no pueden modificarse después de abrir
          la recepción.
        </p>
      )}

      {categoryCompletion && (
        <p className="work-note">
          Solo puedes completar las categorías pendientes por única vez.
          Los nombres, límites, colores y categorías ya guardadas permanecen protegidos.
        </p>
      )}

      {lateConfiguration && (
        <p className="work-note">
          Este periodo no tiene rangos configurados.
          Dirección Académica puede establecerlos
          excepcionalmente por única vez. Después
          de guardarlos, no podrán modificarse.
          Esta operación quedará registrada
          en la auditoría del sistema.
        </p>
      )}

      {!lockedRanges && (
        <div className="work-actions">
          <button
            type="button"
            className="button button-secondary"
            disabled={mutation.busy}
            onClick={exampleRanges}
          >
            Usar rangos de ejemplo
          </button>
        </div>
      )}

      {ranges.map((range, index) => (
        <section
          className="work-section"
          key={index}
        >
          <h4>Nivel {index + 1}</h4>

          <Field
            label="Nombre del desempeño"
            value={range.label}
            minLength={2}
            maxLength={60}
            required
            disabled={lockedRanges || mutation.busy}
            onChange={(e) =>
              updateRange(
                index,
                "label",
                e.target.value,
              )
            }
          />

          <div className="form-grid">
            <Field
              label="Calificación mínima"
              type="number"
              step="any"
              min={minimum}
              max={maximum}
              value={range.minimum}
              required
              disabled={lockedRanges || mutation.busy}
              onChange={(e) =>
                updateRange(
                  index,
                  "minimum",
                  e.target.value,
                )
              }
            />

            <Field
              label="Color del nivel"
              type="color"
              value={range.color}
              disabled={lockedRanges || mutation.busy}
              onChange={(e) =>
                updateRange(
                  index,
                  "color",
                  e.target.value,
                )
              }
            />
          </div>

          <Field
            as="select"
            label="Tipo de resultado"
            value={range.category || ""}
            required
            disabled={readOnly || mutation.busy || (lockedRanges && Boolean(configuration.ranges[index]?.category))}
            onChange={(e) => updateRange(index, "category", e.target.value)}
          >
            <option value="">Selecciona una categoría</option>
            {Object.entries(CATEGORY_LABELS).map(([value, label]) => (
              <option key={value} value={value}>{label}</option>
            ))}
          </Field>

          {!lockedRanges && (
            <div className="work-actions">
              <button
                type="button"
                className="button button-secondary"
                disabled={
                  ranges.length <= 1 ||
                  mutation.busy
                }
                onClick={() => removeRange(index)}
              >
                Eliminar nivel
              </button>
            </div>
          )}
        </section>
      ))}

      {!lockedRanges && (
        <div className="work-actions">
          <button
            type="button"
            className="button button-secondary"
            disabled={
              ranges.length >= 10 || mutation.busy
            }
            onClick={addRange}
          >
            Agregar nivel
          </button>
        </div>
      )}

      {preview.length > 0 && (
        <section className="work-section">
          <h3>Vista previa de clasificación</h3>

          <div className="work-table">
            <table>
              <thead>
                <tr>
                  <th>Desempeño</th>
                  <th>Desde</th>
                  <th>Hasta</th>
                  <th>Tipo de resultado</th>
                </tr>
              </thead>

              <tbody>
                {preview.map((range, index) => (
                  <tr key={index}>
                    <td>
                      <span
                        style={{
                          display: "inline-block",
                          width: 10,
                          height: 10,
                          borderRadius: "50%",
                          backgroundColor:
                            range.color,
                          marginRight: 8,
                        }}
                      />

                      {range.label ||
                        "Nivel sin nombre"}
                    </td>

                    <td>
                      {range.minimum.toFixed(2)}
                    </td>

                    <td>
                      {preview[index + 1]
                        ? `Menor de ${preview[
                            index + 1
                          ].minimum.toFixed(2)}`
                        : maximum.toFixed(2)}
                    </td>
                    <td>{CATEGORY_LABELS[range.category] || "Pendiente"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}

      {validationError && (
        <p role="alert" className="work-note">
          {validationError}
        </p>
      )}

      {!readOnly && (
        <p className="work-help">
          Los rangos de ejemplo son orientativos.
          Dirección Académica debe definir y aprobar
          los criterios institucionales.
        </p>
      )}

      <div className="work-actions">
        {!readOnly && (
          <BusyButton
            type="submit"
            className="button button-primary"
            busy={mutation.busy}
          >
            {categoryCompletion
              ? "Guardar categorías por única vez"
              : lateConfiguration
              ? "Guardar rangos por única vez"
              : "Guardar rangos"}          </BusyButton>
        )}

        <button
          type="button"
          className="button button-secondary"
          disabled={mutation.busy}
          onClick={onClose}
        >
          {readOnly ? "Cerrar" : "Cancelar"}
        </button>
      </div>
    </form>
  );
}