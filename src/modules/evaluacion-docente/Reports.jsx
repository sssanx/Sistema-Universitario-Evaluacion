import { useEffect, useRef, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { Download, Printer } from "lucide-react";
import { useAuth } from "../../app/Auth";
import { api } from "../../shared/api";
import { Field, Modal, BusyButton, Empty, useAsync } from "../../shared/ui";
import {
  Heading,
  LoadState,
  MutationState,
  useMutation,
  Status,
} from "../../shared/Work";
const BASE = "/evaluacion-docente";

function PerformanceLevel({ performance }) {
  return (
    <span
      className="performance-level"
      style={{ "--performance-color": performance?.color || "var(--muted)" }}
    >
      <span className="performance-indicator" aria-hidden="true" />
      {performance?.label || "Sin clasificación"}
    </span>
  );
}

function QuantitativeDiagnosis({ report }) {
  const sections = report.sections || [];
  const questions = report.questions || [];
  const groups = [
    { category: "fortaleza", title: "Fortalezas identificadas", css: "quantitative-strength" },
    { category: "oportunidad", title: "Áreas de oportunidad", css: "quantitative-improvement" },
    { category: "satisfactorio", title: "Resultados satisfactorios", css: "" },
  ];
  const known = new Set(groups.map((group) => group.category));
  const incomplete = [...sections, ...questions].some(
    (item) => !known.has(item.performance?.category)
  );
  return (
    <section className="work-section">
      <h3>Fortalezas y áreas de oportunidad</h3>
      <p className="work-help">
        Diagnóstico cuantitativo según las categorías de los rangos definidos por Dirección Académica.
      </p>
      {incomplete && (
        <p className="work-note">
          Hay resultados sin categoría institucional. Dirección Académica debe completar
          la configuración de rangos. No se deducen categorías a partir de los nombres o colores.
        </p>
      )}
      <div className="quantitative-results">
        {groups.map(({ category, title, css }) => {
          const ss = sections.filter((item) => item.performance?.category === category);
          const qs = questions.filter((item) => item.performance?.category === category);
          return (
            <div key={category} className={`quantitative-card ${css}`}>
              <h4>{title}</h4>
              {ss.length > 0 && (
                <p><strong>Secciones:</strong> {ss.map((item) => `${item.name} (${item.average.toFixed(2)})`).join(", ")}.</p>
              )}
              {qs.length > 0 && (
                <>
                  <p><strong>Preguntas:</strong> {qs.length} de {questions.length}.</p>
                  <ul>{qs.map((item) => <li key={item.id}>{item.text} ({item.average.toFixed(2)})</li>)}</ul>
                </>
              )}
              {!ss.length && !qs.length && (
                <p>{incomplete ? "No hay resultados clasificados en esta categoría hasta el momento." : "No se identificaron resultados en esta categoría."}</p>
              )}
            </div>
          );
        })}
      </div>
      <p className="work-help">
        El diagnóstico cuantitativo es complementario al análisis de comentarios mediante inteligencia artificial y a la retroalimentación de Dirección Académica.
      </p>
    </section>
  );
}
// Los análisis se identifican por periodo, versión y docente.
function analysisKey(period, teacherId) {
  return JSON.stringify([String(period.id), period.version ?? null, String(teacherId)]);
}

function CommentAnalysis({ analysis, comments, admin }) {
  const reviewed = Array.isArray(comments) ? comments : [];
  const samples = Array.isArray(analysis?.comentarios_representativos)
    ? [...new Set(analysis.comentarios_representativos.filter(
        (comment) => typeof comment === "string" && comment.trim()
      ))].slice(0, 5)
    : [];
  const lines = typeof analysis?.analisis === "string" ? analysis.analisis.split("\n") : [];
  const get = (title) => lines.find((line) => line.startsWith(title))?.slice(title.length).trim() || "";
  const topics = [
    ["Fortalezas mencionadas:", "Fortalezas identificadas"],
    ["Áreas de oportunidad:", "Áreas de oportunidad"],
    ["Temas recurrentes:", "Temas recurrentes"],
    ["Recomendaciones sugeridas:", "Recomendaciones identificadas"],
  ];

  return (
    <section className="work-section">
      <h3>Análisis de comentarios</h3>
      {analysis ? (
        <>
          <dl className="work-meta">
            <div><dt>Comentarios incluidos en el análisis</dt><dd>{analysis.total_comentarios_analizados ?? "No disponible"}</dd></div>
            <div><dt>Respuestas de IA interpretadas</dt><dd>{analysis.respuestas_validas ?? "No disponible"}</dd></div>
            <div><dt>Comentarios representativos</dt><dd>{samples.length}</dd></div>
          </dl>
          {analysis.analisis_completo === false && (
            <p className="work-note">Análisis parcial: algunas respuestas de IA no pudieron interpretarse.</p>
          )}
          {analysis.guardado && (
            <p className="work-help">Análisis guardado · {analysis.provider} / {analysis.model}
              {analysis.generated_at ? ` · ${new Date(analysis.generated_at).toLocaleString("es-MX")}` : ""}
            </p>
          )}
          <h4>Resumen ejecutivo</h4>
          <p>{analysis.resumen_ejecutivo || "El servicio no devolvió un resumen ejecutivo."}</p>
          {topics.map(([prefix, title]) => {
            const value = get(prefix);
            return value && <p key={prefix}><strong>{title}:</strong> {value}</p>;
          })}
          <h4>Comentarios representativos</h4>
          {samples.length ? samples.map((comment) => (
            <blockquote className="work-comment" key={comment}>{comment}</blockquote>
          )) : <p className="work-help">No se identificaron comentarios representativos verificables.</p>}
          <p className="work-help">Análisis asistido por IA basado en comentarios revisados. Requiere revisión humana.</p>
        </>
      ) : (
        <p className="work-help">{reviewed.length
          ? "Selecciona Analizar con IA para generar el resumen y los comentarios representativos."
          : "No hay comentarios publicados para este informe."}</p>
      )}
      {admin && reviewed.length > 0 && (
        <details className="no-print">
          <summary className="text-link">Consultar todos los comentarios revisados ({reviewed.length})</summary>
          {reviewed.map((comment, index) => (
            <blockquote className="work-comment" key={index}>{comment}</blockquote>
          ))}
        </details>
      )}
    </section>
  );
}

export function Results() {
  const { user } = useAuth(),
    admin = user.role === "administrador",
    [params] = useSearchParams();
  const periods = useAsync(() => api(`${BASE}/periodos`), []),
    [selection, setSelection] = useState("");
  const id = selection || params.get("periodo") || periods.data?.[0]?.id || "";
  const [analisisIA, setAnalisisIA] = useState({});
  const [cargandoIA, setCargandoIA] = useState(null);
  const [errorIA, setErrorIA] = useState(null);
  const [loteIA, setLoteIA] = useState(null);
  const loteControl = useRef(null);
  const [loteActivo, setLoteActivo] = useState(false);
  useEffect(() => () => {
    if (loteControl.current) loteControl.current.detener = true;
  }, []);

  const [teacherFilter, setTeacherFilter] = useState("");
  const period = periods.data?.find((p) => String(p.id) === String(id));
  const visible = period && (admin || period.status === "publicado");
  const state = useAsync(
    () =>
      visible ? api(`${BASE}/resultados?period_id=${id}`) : Promise.resolve([]),
    [id, visible],
  );
  const plans = useAsync(
    () => visible ? api(`${BASE}/planes`) : Promise.resolve([]),
    [visible],
  );
  const feedbacks = useAsync(
    () =>
      visible && id
        ? api(`${BASE}/retroalimentacion?period_id=${id}`)
        : Promise.resolve([]),
    [id, visible],
  );
  const guardadosIA = useAsync(
    () => visible && period?.status === "publicado"
      ? api(`${BASE}/analisis-ia?period_id=${encodeURIComponent(id)}`)
      : Promise.resolve(null),
    [id, visible, period?.version, period?.status],
  );
  function analisisDocente(teacherId) {
    const key = analysisKey(period, teacherId);
    if (Object.prototype.hasOwnProperty.call(analisisIA, key)) return analisisIA[key] || undefined;
    if (String(guardadosIA.data?.period_id) !== String(id)) return undefined;
    return guardadosIA.data?.resultados?.find(
      (item) => String(item.teacher_id) === String(teacherId)
    );
  }
  async function analizarDocente(teacherId, regenerar = false) {
    if (!period || cargandoIA !== null || loteControl.current) return;
    const key = analysisKey(period, teacherId);
    setCargandoIA(key);
    setErrorIA(null);
    try {
      const respuesta = await api(
        `${BASE}/analisis-ia?period_id=${encodeURIComponent(id)}&teacher_id=${encodeURIComponent(teacherId)}${regenerar ? "&regenerar=true" : ""}`,
        { method: "POST" }
      );
      const resultado = respuesta.resultados?.find(
        (item) => String(item.teacher_id) === String(teacherId)
      );
      if (!resultado) {
        throw new Error("No se recibió un análisis de la IA.");
      }
      setAnalisisIA((anteriores) => ({
        ...anteriores,
        [key]: resultado,
      }));
    } catch (error) {
      setErrorIA({ key, message: error.message || "No se pudo generar el análisis." });
    } finally {
      setCargandoIA(null);
    }
  }
  async function analizarTodos() {
    if (!admin || period?.status !== "publicado" || cargandoIA !== null || loteControl.current) return;
    const control = { detener: false };
    loteControl.current = control;
    setLoteActivo(true);
    setErrorIA(null);
    const periodoLote = period;
    const url = `${BASE}/analisis-ia/lote?period_id=${encodeURIComponent(periodoLote.id)}`;
    let avance = { periodId: String(periodoLote.id), total: 0, guardados: 0,
      obtenidos: 0, omitidos: 0, fallos: [], actual: "", mensaje: "Consultando análisis vigentes..." };
    const publicar = (cambios) => {
      avance = { ...avance, ...cambios };
      setLoteIA(avance);
    };
    const guardarEnVista = (resultados) => {
      setAnalisisIA((anteriores) => {
        const siguientes = { ...anteriores };
        for (const resultado of resultados) {
          siguientes[analysisKey(periodoLote, resultado.teacher_id)] = resultado;
        }
        return siguientes;
      });
    };
    publicar({});
    try {
      const plan = await api(url);
      if (String(plan.period_id) !== String(periodoLote.id) || !Array.isArray(plan.docentes)) {
        throw new Error("No se recibió un plan válido.");
      }
      const guardados = plan.docentes.filter((d) => d.estado === "guardado");
      const pendientes = plan.docentes.filter((d) => d.estado === "pendiente");
      const omitidos = plan.docentes.filter((d) => d.estado === "no_disponible");
      // El plan del servidor, no el filtro visual, decide qué docentes procesar.
      guardarEnVista(guardados.map((d) => d.resultado));
      setAnalisisIA((anteriores) => {
        const siguientes = { ...anteriores };
        for (const d of [...pendientes, ...omitidos]) siguientes[analysisKey(periodoLote, d.teacher_id)] = null;
        return siguientes;
      });
      publicar({ total: guardados.length + pendientes.length, guardados: guardados.length,
        omitidos: omitidos.length, mensaje: "Procesando docentes..." });
      for (const docente of pendientes) {
        if (control.detener) break;
        publicar({ actual: docente.teacher_name });
        try {
          const respuesta = await api(`${url}&teacher_id=${encodeURIComponent(docente.teacher_id)}`, { method: "POST" });
          const resultado = respuesta.resultado;
          if (String(respuesta.period_id) !== String(periodoLote.id) ||
              String(resultado?.teacher_id) !== String(docente.teacher_id) || resultado?.guardado !== true) {
            throw new Error("No se recibió un análisis guardado.");
          }
          guardarEnVista([resultado]);
          publicar({ obtenidos: avance.obtenidos + 1 });
        } catch (error) {
          publicar({ fallos: [...avance.fallos, { id: docente.teacher_id, nombre: docente.teacher_name,
            mensaje: error.message || "No se pudo obtener el análisis." }] });
        }
      }
      publicar({ actual: "", mensaje: control.detener ? "Procesamiento pausado. Puedes reanudarlo."
        : avance.fallos.length ? "Proceso terminado con pendientes por reintentar." : "Procesamiento finalizado." });
    } catch (error) {
      publicar({ actual: "", mensaje: error.message || "No se pudo iniciar el procesamiento." });
    } finally {
      loteControl.current = null;
      setLoteActivo(false);
    }
  }

  const loteVisible = loteIA && loteIA.periodId === String(id) ? loteIA : null;
  return (
    <>
      <img
        src="/brand/uto-marca-agua.png"
        className="report-watermark"
        alt=""
        aria-hidden="true"
      />

      <div className="no-print">
        <Heading
          eyebrow={
            admin
              ? "Evaluación docente / Coordinación"
              : "Evaluación docente / Docente"
          }
          title={admin ? "Resultados por periodo" : "Mis resultados"}
          action={
            visible && (
              <div className="work-actions no-print">
                <a
                  className="button button-secondary"
                  href={`/api/v1${BASE}/reportes.csv?period_id=${id}`}
                >
                  <Download size={16} /> Exportar CSV
                </a>

                <a
                className="button button-secondary"
                href={`/api/v1${BASE}/reportes.xlsx?period_id=${id}${
                  teacherFilter
                    ? `&teacher_id=${encodeURIComponent(teacherFilter)}`
                    : ""
                }`}
              >
                <Download size={16} /> Exportar Excel
              </a>
                <button
                  className="button button-secondary"
                  onClick={() => window.print()}
                >
                  <Printer size={16} /> Imprimir informe
                </button>
              </div>
            )
          }
        >
          {admin
            ? "Consulta resultados agregados y verifica el umbral de privacidad antes de publicar."
            : "Consulta tus resultados y los comentarios revisados después de su publicación."}
        </Heading>
      </div>
      <LoadState state={periods} empty="No hay periodos asignados">
        <div className="work-toolbar no-print">
          <Field
            as="select"
            label="Periodo de evaluación"
            disabled={loteActivo || cargandoIA !== null}
            value={id}
            onChange={(e) => { setTeacherFilter(""); setSelection(e.target.value); }}
          >
            {periods.data?.map((p) => (
              <option key={p.id} value={p.id}>
                {p.title}
              </option>
            ))}
          </Field>
          {admin && visible && (
            <Field
              as="select"
              label="Filtrar por docente"
              value={teacherFilter}
              onChange={(e) => setTeacherFilter(e.target.value)}
            >
              <option value="">Todos los docentes</option>

              {state.data?.map((report) => (
                <option
                  key={report.teacher_id}
                  value={String(report.teacher_id)}
                >
                  {report.teacher_name}
                </option>
              ))}
            </Field>
          )}

          {period && (
            <Status value={period.status}>
              {period.status === "publicado"
                ? "Publicado"
                : "Pendiente de publicación"}
            </Status>
          )}
        </div>
        {admin && period?.status === "publicado" && (
          <section className="work-section no-print">
            <h3>Procesamiento de análisis de IA</h3>
            <p className="work-help">Se incluyen todos los docentes del periodo, independientemente del filtro. Se reutilizan los análisis vigentes y se respeta el mínimo de participantes.</p>
            <div className="work-actions">
              <button type="button" className="button button-primary"
                disabled={loteActivo || cargandoIA !== null}
                onClick={analizarTodos}>
                {loteActivo ? "Procesando docentes..." : loteVisible ? "Reanudar / reintentar pendientes" : "Analizar todos los docentes"}
              </button>
              {loteActivo && <button type="button" className="button button-secondary"
                onClick={() => { if (loteControl.current) loteControl.current.detener = true; }}>
                Pausar después del docente actual
              </button>}
            </div>
            {loteVisible && (
              <div aria-live="polite">
                <p className="work-help">{loteVisible.mensaje}</p>
                {loteVisible.actual && <p>Docente actual: {loteVisible.actual}</p>}
                <progress aria-label="Avance de análisis guardados" max={Math.max(1, loteVisible.total)}
                  value={loteVisible.guardados + loteVisible.obtenidos} />
                <dl className="work-meta">
                  <div><dt>Docentes elegibles</dt><dd>{loteVisible.total}</dd></div>
                  <div><dt>Recuperados al iniciar</dt><dd>{loteVisible.guardados}</dd></div>
                  <div><dt>Resueltos durante el proceso</dt><dd>{loteVisible.obtenidos}</dd></div>
                  <div><dt>Sin resultados suficientes</dt><dd>{loteVisible.omitidos}</dd></div>
                  <div><dt>Pendientes (incluye fallidos)</dt><dd>{loteVisible.total - loteVisible.guardados - loteVisible.obtenidos}</dd></div>
                  <div><dt>Fallidos</dt><dd>{loteVisible.fallos.length}</dd></div>
                </dl>
                {loteVisible.fallos.length > 0 && <ul>{loteVisible.fallos.map((f) => (
                  <li key={f.id}>{f.nombre}: {f.mensaje}</li>
                ))}</ul>}
              </div>
            )}
            <p className="work-help">Mantén abierta esta página durante el proceso. Los análisis guardados se conservan si sales o recargas.</p>
          </section>
        )}
        {!visible ? (
          <Empty title="Resultados pendientes de publicación">
            El área responsable debe cerrar la recepción, revisar los
            comentarios y publicar el periodo.
          </Empty>
        ) : (
          <LoadState
            state={state}
            empty="No hay resultados registrados para este periodo"
          >
            {state.data
              ?.filter(
                (report) =>
                  !teacherFilter ||
                  String(report.teacher_id) === teacherFilter
              )
              .map((report) => (<article className="work-report" key={report.teacher_id} data-teacher-id={report.teacher_id}>

                <header className="report-institutional-header">
                  <img
                    src="/brand/uto-encabezado.png"
                    alt="Universidad Tecnológica de Oriental"
                    className="report-header-image"
                  />

                  <h2>Resultados de Evaluación Docente</h2>
                  <p>{report.period_title}</p>
                </header>
                <span className="eyebrow">
                  {report.period_title} ·{" "}
                  {report.published ? "Publicado" : "Vista interna"}
                </span>
                <h2>{report.teacher_name}</h2>
                <div className="work-actions no-print">
                  <button
                    type="button"
                    className="button button-secondary"
                    onClick={() => {
                      const teacherId = String(report.teacher_id);
                      document.querySelectorAll(".work-report").forEach((element) => {
                        element.classList.toggle(
                          "print-selected",
                          element.dataset.teacherId === teacherId
                        );
                      });
                      document.body.dataset.printTeacher = teacherId;
                      window.addEventListener(
                        "afterprint",
                        () => {
                          delete document.body.dataset.printTeacher;
                          document.querySelectorAll(".work-report").forEach((element) => {
                            element.classList.remove("print-selected");
                          });
                        },
                        { once: true }
                      );
                      window.print();
                    }}
                  >
                    Descargar PDF
                  </button>
                </div>
                {report.subjects?.length > 0 && (
                  <p className="work-help">
                    <strong>Asignaturas:</strong> {report.subjects.join(", ")}
                  </p>
                )}
                {report.careers?.length > 0 && (
                  <p className="work-help">
                    <strong>Carreras:</strong> {report.careers.join(", ")}
                  </p>
                )}
                {report.available ? (
                  <>
                    <dl className="work-meta">
                      <div>
                        <dt>Promedio ponderado</dt>
                        <dd>
                          <span className="result-average">
                            {report.average.toFixed(2)}
                          </span>{" "}
                          / {Math.max(...report.scale.map((o) => o.value))}
                        </dd>
                      </div>
                      <div>
                        <dt>Evaluaciones recibidas</dt>
                        <dd>{report.response_count}</dd>
                      </div>
                      <div>
                      <dt>Participantes</dt>
                      <dd>{report.participant_count}</dd>
                    </div>

                    <div>
                      <dt>Nivel de desempeño</dt>
                      <dd>
                        <PerformanceLevel performance={report.performance} />
                      </dd>
                    </div>
                    </dl>
                    <div
                      className="work-bars"
                      aria-label="Gráfica del promedio general"
                    >
                      <div className="work-bar">
                        <div>
                          <span>Promedio general de evaluación</span>

                          <strong>
                            {report.average.toFixed(2)} /{" "}
                            {Math.max(...report.scale.map((o) => o.value))}
                          </strong>
                        </div>

                        <div className="work-bar-track" aria-hidden="true">
                          <span
                            style={{
                              width: `${Math.min(
                                100,
                                Math.max(
                                  0,
                                  (report.average /
                                    Math.max(...report.scale.map((o) => o.value))) *
                                  100
                                )
                              )}%`,
                            }}
                          />
                        </div>
                      </div>
                    </div>

                    <h3>Promedios por sección</h3>
                    <div className="work-bars"
                      aria-label="Promedios por sección"
                    >
                      {report.sections.map((s) => (
                        <div key={s.name} className="work-bar">
                          <div>
                            <span>{s.name}</span>
                            <strong>{s.average.toFixed(2)}</strong>
                          </div>
                          <PerformanceLevel performance={s.performance} />
                          <div className="work-bar-track" aria-hidden="true">
                            <span
                              style={{
                                width: `${(100 * s.average) / Math.max(...report.scale.map((o) => o.value))}%`,
                              }}
                            />
                          </div>
                        </div>
                      ))}
                    </div>
                    <details className="question-results-table">
                      <summary className="text-link">Consultar resultados por pregunta</summary>
                      <div
                        className="work-table"
                        role="region"
                        aria-label={`Resultados de ${report.teacher_name}`}
                        tabIndex={0}
                      >
                        <table>
                          <thead>
                            <tr>
                              <th>Sección y pregunta</th>
                              <th>Peso</th>
                              <th>Promedio</th>
                              <th>Nivel de desempeño</th>
                            </tr>
                          </thead>
                          <tbody>
                            {report.questions.map((q) => (
                              <tr key={q.id}>
                                <td>
                                  {q.text}
                                  <small>{q.section}</small>
                                </td>
                                <td>{q.weight}</td>
                                <td>{q.average.toFixed(2)}</td>
                                <td><PerformanceLevel performance={q.performance} /></td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    </details>


                    <QuantitativeDiagnosis report={report} />

                    <div className="work-bars question-chart-grid" aria-label="Gráfica de resultados por pregunta">
                      <h4>Promedios por pregunta</h4>
                      {report.questions.map((q) => (
                        <div key={q.id} className="work-bar">
                          <div>
                            <span>{q.text}</span>
                            <strong>{q.average.toFixed(2)}</strong>
                          </div>
                          <PerformanceLevel performance={q.performance} />
                          <div className="work-bar-track" aria-hidden="true">
                            <span
                              style={{
                                width: `${(q.average / Math.max(...report.scale.map((o) => o.value))) * 100}%`,
                              }}
                            />
                          </div>
                        </div>
                      ))}
                    </div>
                    <div className="work-actions no-print">
                      <button
                        type="button"
                        className="button button-secondary"
                        disabled={cargandoIA !== null || loteActivo}
                        onClick={() => analizarDocente(report.teacher_id)}
                      >
                        {cargandoIA === analysisKey(period, report.teacher_id)
                          ? "Analizando con IA..."
                          : analisisDocente(report.teacher_id)?.guardado ? "Consultar análisis" : "Analizar con IA"}
                      </button>
                      {admin && report.published && analisisDocente(report.teacher_id)?.guardado && (
                        <button type="button" className="button button-secondary"
                          disabled={cargandoIA !== null || loteActivo}
                          onClick={() => analizarDocente(report.teacher_id, true)}>
                          Regenerar análisis
                        </button>
                      )}
                    </div>
                    {errorIA?.key === analysisKey(period, report.teacher_id) && (
                      <p role="alert" className="work-help no-print">{errorIA.message}</p>
                    )}
                    <CommentAnalysis
                      analysis={analisisDocente(report.teacher_id)}
                      comments={report.comments}
                      admin={admin}
                    />
                    <section className="work-section">
                      <h3>Retroalimentación de Dirección Académica</h3>
                      {admin && report.available && !feedbacks.data?.some(
                        (item) =>
                          String(item.teacher_id) === String(report.teacher_id) &&
                          String(item.period_id) === String(id)
                      ) && (
                          <form
                            className="work-section no-print"
                            onSubmit={async (e) => {
                              e.preventDefault();
                              const form = e.currentTarget;
                              const feedback = new FormData(form).get("feedback");
                              try {
                                await api(`${BASE}/retroalimentacion`, {
                                  method: "POST",
                                  body: {
                                    period_id: Number(id),
                                    teacher_id: report.teacher_id,
                                    feedback,
                                  },
                                });
                                await feedbacks.refresh();
                                form.reset();
                              } catch (error) {
                                alert(error.message || "No se pudo guardar la retroalimentación.");
                              }
                            }}
                          >
                            <h3>Registrar retroalimentación</h3>
                            <textarea
                              name="feedback"
                              required
                              minLength={10}
                              maxLength={4000}
                              rows={4}
                              placeholder="Escribe la retroalimentación de Dirección Académica..."
                            />
                            <div className="work-actions">
                              <button type="submit" className="button button-primary">
                                Guardar retroalimentación
                              </button>
                            </div>
                          </form>
                        )}
                      {(() => {
                        const feedback = feedbacks.data?.find(
                          (item) =>
                            String(item.teacher_id) === String(report.teacher_id) &&
                            String(item.period_id) === String(id)
                        );
                        if (feedbacks.loading) {
                          return (
                            <p className="work-help">Cargando retroalimentación...</p>
                          );
                        }
                        return (
                          <p className="work-help">
                            {feedback?.feedback ||
                              "Pendiente de registrar por Dirección Académica."}
                          </p>
                        );
                      })()}
                    </section>
                    <section className="work-section">
                      <h3>Plan de acción</h3>
                      {admin && (
                        <div className="work-actions no-print">
                          <Link
                            className="button button-secondary"
                            to={`${BASE}/direccion/planes-accion`}
                          >
                            Ir a planes de mejora
                          </Link>
                        </div>
                      )}
                      {(() => {
                        const plan = plans.data?.find(
                          (p) =>
                            String(p.teacher_id) === String(report.teacher_id) &&
                            String(p.period_id) === String(id)
                        );
                        if (plans.loading) {
                          return <p className="work-help">Cargando plan de mejora...</p>;
                        }
                        if (!plan) {
                          return (
                            <p className="work-help">
                              No hay un plan de mejora registrado para este docente y período.
                            </p>
                          );
                        }
                        return (
                          <div>
                            <p><strong>Acción de mejora:</strong> {plan.action}</p>
                            <p><strong>Evidencia esperada:</strong> {plan.expected_evidence || "No registrada"}</p>
                            <p><strong>Evidencia entregada:</strong> {plan.evidence || "No registrada"}</p>
                            <p><strong>Fecha de cumplimiento:</strong> {new Date(plan.due_date).toLocaleDateString("es-MX", { timeZone: "UTC" })}</p>
                            <p><strong>Estado:</strong> {plan.status}</p>
                          </div>
                        );
                      })()}
                    </section>

                    <section className="report-signatures">
                      <h3>Validación del informe</h3>

                      <div className="report-signatures-grid">
                        <div className="report-signature">
                          <div className="report-signature-line" />
                          <strong>{report.teacher_name}</strong>
                          <span>Docente evaluado</span>
                        </div>

                        <div className="report-signature">
                          <div className="report-signature-line" />
                          <strong>Dirección Académica</strong>
                          <span>Nombre y firma</span>
                        </div>
                      </div>
                    </section>
                  </>
                ) : (
                  <p className="work-note">{report.reason}</p>
                )}
              </article>
              ))}
          </LoadState>
        )}
      </LoadState>
    </>
  );
}
export function TeacherSubjects() {
  const state = useAsync(() => api(`${BASE}/asignaciones`), []);
  return (
    <>
      <Heading eyebrow="Evaluación docente / Docente" title="Mis asignaturas">
        Asignaturas y grupos incluidos en tus periodos de evaluación. La
        participación individual de estudiantes permanece reservada.
      </Heading>
      <LoadState state={state} empty="No hay asignaturas asignadas">
        <div className="work-records">
          {state.data?.map((a, i) => (
            <article className="work-record" key={`${a.period_id}-${i}`}>
              <div>
                <span className="record-code">
                  {a.period_title} · {a.group_name}
                </span>
                <h2>{a.subject}</h2>
              </div>
              <Link
                className="button button-secondary"
                to={`${BASE}/docente/resultados?periodo=${a.period_id}`}
              >
                Consultar resultados del periodo
              </Link>
            </article>
          ))}
        </div>
      </LoadState>
    </>
  );
}
export function ModerateComments() {
  const periods = useAsync(() => api(`${BASE}/periodos`), []),
    [selection, setSelection] = useState("");
  const id = selection || periods.data?.[0]?.id || "",
    period = periods.data?.find((p) => String(p.id) === String(id));
  const state = useAsync(
    () =>
      id ? api(`${BASE}/comentarios?period_id=${id}`) : Promise.resolve([]),
    [id],
  );
  const [selected, setSelected] = useState(null),
    mutation = useMutation();
  const [teacherFilter, setTeacherFilter] = useState("");
  async function submit(e) {
    e.preventDefault();
    const form = new FormData(e.currentTarget);
    if (
      await mutation.run(async () => {
        await api(`${BASE}/comentarios/${selected.id}/revision`, {
          method: "POST",
          body: { public_comment: form.get("public_comment") },
        });
        await state.refresh();
      }, "Revisión del comentario guardada.")
    )
      setSelected(null);
  }
  return (
    <>
      <Heading
        eyebrow="Evaluación docente / Revisión previa"
        title="Comentarios para publicación"
        action={
          <Link
            className="button button-secondary"
            to={`${BASE}/direccion/periodos`}
          >
            Volver a periodos
          </Link>
        }
      >
        Retira nombres, contactos y referencias que identifiquen a estudiantes
        antes de publicar los comentarios al docente.
      </Heading>
      {!selected && <MutationState state={mutation} />}
      <LoadState state={periods} empty="No hay periodos registrados">
        <div className="work-toolbar">
          <Field
            label="Periodo"
            as="select"
            value={id}
            onChange={(e) => {
              setTeacherFilter("");
              setSelection(e.target.value);
            }}
          >
            {periods.data?.map((p) => (
              <option key={p.id} value={p.id}>
                {p.title}
              </option>
            ))}
          </Field>
          <Field
            label="Docente"
            as="select"
            value={teacherFilter}
            onChange={(e) => setTeacherFilter(e.target.value)}
          >
            <option value="">Todos los docentes</option>
            {[
              ...new Map(
                (state.data || [])
                  .filter((c) => c.teacher_id)
                  .map((c) => [
                    String(c.teacher_id),
                    c.teacher_name || `Docente ${c.teacher_id}`,
                  ])
              ).entries(),
            ].map(([teacherId, teacherName]) => (
              <option key={teacherId} value={teacherId}>
                {teacherName}
              </option>
            ))}
          </Field>
        </div>
        <LoadState state={state} empty="No hay comentarios en este periodo">
          <div className="work-records">
            {state.data
              ?.filter(
                (c) => !teacherFilter || String(c.teacher_id) === teacherFilter
              )
              .map((c) => (
                <article className="work-record" key={c.id}>
                  <div>
                    <div
                      style={{
                        display: "flex",
                        alignItems: "center",
                        justifyContent: "space-between",
                        gap: 12,
                        flexWrap: "wrap",
                        marginBottom: 16,
                      }}
                    >
                      <strong>
                        {c.teacher_name || "Docente sin nombre registrado"}
                      </strong>
                      <Status value={c.reviewed ? "validado" : "pendiente"}>
                        {c.reviewed ? "Revisado" : "Pendiente de revisión"}
                      </Status>
                    </div>
                    <div style={{ marginBottom: c.reviewed ? 16 : 0 }}>
                      <p className="work-help" style={{ marginBottom: 6 }}>
                        Comentario original
                      </p>
                      <p style={{ margin: 0, whiteSpace: "pre-wrap" }}>
                        {c.comment}
                      </p>
                    </div>
                    {c.reviewed && (
                      <div
                        style={{
                          padding: 12,
                          borderRadius: 8,
                          background: "rgba(127, 127, 127, 0.07)",
                        }}
                      >
                        <p className="work-help" style={{ marginTop: 0, marginBottom: 6 }}>
                          Versión para publicar
                        </p>
                        <p style={{ margin: 0, whiteSpace: "pre-wrap" }}>
                          {c.public_comment || "Excluido del informe"}
                        </p>
                      </div>
                    )}
                  </div>
                  {period?.status !== "publicado" && (
                    <button
                      className="button button-secondary"
                      onClick={() => {
                        mutation.clear();
                        setSelected(c);
                      }}
                    >
                      Revisar comentario
                    </button>
                  )}
                </article>
              ))}
          </div>
        </LoadState>
      </LoadState>
      {selected && (
        <Modal
          title="Revisar comentario"
          onClose={() => {
            if (!mutation.busy) setSelected(null);
          }}
        >
          <form onSubmit={submit}>
            <MutationState state={mutation} />
            <p className="work-help">Original reservado al área revisora</p>
            <blockquote className="work-comment">{selected.comment}</blockquote>
            <Field
              name="public_comment"
              label="Texto para el informe del docente"
              as="textarea"
              rows={6}
              maxLength={2000}
              defaultValue={
                selected.reviewed ? selected.public_comment : selected.comment
              }
              hint="Retira datos identificables. Deja este campo vacío para excluir el comentario del informe."
            />
            <div className="work-actions">
              <BusyButton
                type="submit"
                busy={mutation.busy}
                className="button button-primary"
              >
                Guardar revisión
              </BusyButton>
              <button
                type="button"
                disabled={mutation.busy}
                className="button button-secondary"
                onClick={() => setSelected(null)}
              >
                Cancelar
              </button>
            </div>
          </form>
        </Modal>
      )}
    </>
  );
}
