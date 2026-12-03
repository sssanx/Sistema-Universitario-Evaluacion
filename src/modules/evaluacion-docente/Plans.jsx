import { useState } from "react";
import { useAuth } from "../../app/Auth";
import { api, date } from "../../shared/api";
import { Field, Modal, BusyButton, useAsync } from "../../shared/ui";
import {
  Heading,
  LoadState,
  MutationState,
  useMutation,
  Status,
} from "../../shared/Work";

const BASE = "/evaluacion-docente";
const STATUS_LABELS = {
  pendiente: "Pendiente",
  en_proceso: "En proceso",
  en_revision: "En revisión",
  concluido: "Concluido",
};

export default function Plans() {
  const { user } = useAuth();
  const admin = user.role === "administrador";
  const state = useAsync(() => api(`${BASE}/planes`), []);
  const periods = useAsync(
    () => (admin ? api(`${BASE}/periodos`) : Promise.resolve([])),
    [admin],
  );
  const people = useAsync(
    () => (admin ? api(`${BASE}/personas`) : Promise.resolve([])),
    [admin],
  );
  const [dialog, setDialog] = useState(null);
  const mutation = useMutation();
  const published = (periods.data || []).filter((p) => p.status === "publicado");
  const creating = admin && dialog?.mode === "create";
  const reviewing = admin && dialog?.mode === "review";
  const plan = dialog?.plan;

  function open(mode, plan = null) {
    mutation.clear();
    setDialog({ mode, plan });
  }

  async function submit(e) {
    e.preventDefault();
    const form = new FormData(e.currentTarget);
    if (await mutation.run(async () => {
      if (creating) {
        await api(`${BASE}/planes`, {
          method: "POST",
          body: {
            period_id: Number(form.get("period_id")),
            teacher_id: form.get("teacher_id"),
            opportunity_area: form.get("opportunity_area"),
            action: form.get("action"),
            implementation_date: new Date(form.get("implementation_date")).toISOString(),
            due_date: new Date(form.get("due_date")).toISOString(),
            expected_evidence: form.get("expected_evidence"),
          },
        });
      } else if (reviewing) {
        await api(`${BASE}/planes/${plan.id}/revision`, {
          method: "POST",
          body: {
            review_notes: form.get("review_notes"),
            status: form.get("status"),
            version: plan.version,
          },
        });
      } else {
        await api(`${BASE}/planes/${plan.id}/avance`, {
          method: "POST",
          body: {
            evidence: form.get("evidence"),
            status: form.get("status"),
            version: plan.version,
          },
        });
      }
      await state.refresh();
    }, creating ? "Plan de mejora guardado." : reviewing ? "Revisión guardada." : "Avance guardado.")) {
      setDialog(null);
    }
  }

  return (
    <>
      <Heading
        eyebrow="Evaluación docente / Seguimiento"
        title={admin ? "Planes de mejora" : "Mi plan de mejora"}
        action={admin && (
          <button className="button button-primary" onClick={() => open("create")}>
            Registrar plan
          </button>
        )}
      >
        {admin
          ? "Acuerda acciones a partir de resultados publicados y revisa las evidencias de cumplimiento."
          : "Consulta las acciones acordadas, registra avances y entrega evidencias para su revisión."}
      </Heading>
      {!dialog && <MutationState state={mutation} />}
      <LoadState state={state} empty="No hay planes de mejora registrados">
        <div className="work-records">
          {state.data?.map((p) => (
            <article className="work-record" key={p.id}>
              <div>
                <span className="record-code">
                  {p.period_title}{admin && ` · ${p.teacher_name}`}
                </span>
                <h2>{p.action}</h2>
                <Status value={p.status}>{STATUS_LABELS[p.status] || p.status}</Status>
                <dl className="work-meta">
                  <div><dt>Área de oportunidad</dt><dd>{p.opportunity_area || "Sin registrar"}</dd></div>
                  <div><dt>Responsable</dt><dd>{p.responsible || p.teacher_name}</dd></div>
                  <div><dt>Implementación</dt><dd>{p.implementation_date ? date(p.implementation_date) : "Sin registrar"}</dd></div>
                  <div><dt>Seguimiento</dt><dd>{date(p.due_date)}</dd></div>
                  <div><dt>Evidencia esperada</dt><dd>{p.expected_evidence || "Sin registrar"}</dd></div>
                </dl>
                {p.evidence && <p><strong>Avance y evidencia:</strong> {p.evidence}</p>}
                {p.review_notes && <p><strong>Última observación de Dirección Académica:</strong> {p.review_notes}</p>}
                {p.reviewed_at && <p className="work-help">Última revisión: {date(p.reviewed_at)}</p>}
              </div>
              {!admin && ["pendiente", "en_proceso"].includes(p.status) && (
                <button className="button button-secondary" onClick={() => open("progress", p)}>
                  Registrar avance
                </button>
              )}
              {admin && p.status === "en_revision" && (
                <button className="button button-secondary" onClick={() => open("review", p)}>
                  Revisar evidencias
                </button>
              )}
            </article>
          ))}
        </div>
      </LoadState>
      {dialog && (
        <Modal
          title={creating ? "Registrar plan de mejora" : reviewing ? "Revisar evidencias" : "Registrar avance del plan"}
          onClose={() => { if (!mutation.busy) setDialog(null); }}
        >
          <form onSubmit={submit}>
            <MutationState state={mutation} />
            {creating ? (
              <LoadState state={periods}>
                <LoadState state={people}>
                  <Field label="Periodo publicado" name="period_id" as="select" required defaultValue="">
                    <option value="" disabled>Selecciona el periodo</option>
                    {published.map((p) => <option key={p.id} value={p.id}>{p.title}</option>)}
                  </Field>
                  <Field label="Docente" name="teacher_id" as="select" required defaultValue="">
                    <option value="" disabled>Selecciona la cuenta</option>
                    {people.data?.filter((p) => p.role === "docente").map((p) => (
                      <option key={p.id} value={p.id}>{p.name}</option>
                    ))}
                  </Field>
                  <Field label="Área de oportunidad" name="opportunity_area" required minLength={3} maxLength={4000} />
                  <Field label="Acción acordada" name="action" as="textarea" required minLength={10} maxLength={4000} />
                  <p className="work-help">Responsable: el docente seleccionado.</p>
                  <Field label="Fecha de implementación" name="implementation_date" type="datetime-local" required />
                  <Field label="Fecha de seguimiento" name="due_date" type="datetime-local" required />
                  <Field label="Evidencia esperada" name="expected_evidence" as="textarea" required minLength={3} maxLength={4000} />
                  <p className="work-help">El plan inicia como Pendiente. Solo se admiten planes para docentes con resultados publicados que alcancen el mínimo de participantes.</p>
                </LoadState>
              </LoadState>
            ) : reviewing ? (
              <>
                <p><strong>Docente:</strong> {plan.teacher_name}</p>
                <p><strong>Acción:</strong> {plan.action}</p>
                <p><strong>Evidencia esperada:</strong> {plan.expected_evidence || "Sin registrar"}</p>
                <p><strong>Evidencia entregada:</strong> {plan.evidence}</p>
                <Field label="Observaciones de revisión" name="review_notes" as="textarea" required minLength={3} maxLength={4000} />
                <Field label="Decisión" name="status" as="select" required defaultValue="">
                  <option value="" disabled>Selecciona una decisión</option>
                  <option value="concluido">Aprobar y concluir</option>
                  <option value="en_proceso">Devolver para correcciones</option>
                </Field>
              </>
            ) : (
              <>
                <p>{plan.action}</p>
                <p><strong>Evidencia esperada:</strong> {plan.expected_evidence || "Sin registrar"}</p>
                {plan.review_notes && <p><strong>Última observación:</strong> {plan.review_notes}</p>}
                <Field label="Avance y evidencia de cumplimiento" name="evidence" as="textarea" rows={5} required minLength={3} maxLength={4000} defaultValue={plan.evidence} />
                <Field label="Estado del avance" name="status" as="select" required defaultValue="">
                  <option value="" disabled>Selecciona el estado</option>
                  <option value="en_proceso">En proceso</option>
                  <option value="en_revision">Enviar a revisión</option>
                </Field>
              </>
            )}
            <div className="work-actions">
              <BusyButton type="submit" className="button button-primary" busy={mutation.busy} disabled={creating && (!published.length || !people.data?.some((p) => p.role === "docente"))}>
                {creating ? "Guardar plan" : reviewing ? "Guardar revisión" : "Guardar avance"}
              </BusyButton>
              <button type="button" disabled={mutation.busy} onClick={() => setDialog(null)} className="button button-secondary">Cancelar</button>
            </div>
          </form>
        </Modal>
      )}
    </>
  );
}
