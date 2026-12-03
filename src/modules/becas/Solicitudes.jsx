import { useState } from "react";
import { Link } from "react-router-dom";
import {
  Clock,
  CheckCircle,
  AlertCircle,
  FileText,
  Upload,
  Calendar,
  Eye,
  ShieldCheck,
  MessageSquare,
  CreditCard,
  Building2,
  Award,
  Printer,
  Bell,
  ExternalLink,
  Check,
} from "lucide-react";
import { api, date } from "../../shared/api";
import { useAuth } from "../../app/Auth";
import { Modal, Field, BusyButton, Alert, useAsync, Badge } from "../../shared/ui";
import { DOCUMENTOS_BECA, ESTADOS_BECA } from "../../../shared/becas";
import Anexo1Modal from "./Anexo1Modal";

export default function Solicitudes() {
  const { user } = useAuth();
  const [activeTab, setActiveTab] = useState("solicitudes");
  const [selectedAppId, setSelectedAppId] = useState(null);
  const [uploadKind, setUploadKind] = useState("kardex");
  const [uploadFile, setUploadFile] = useState(null);
  const [uploading, setUploading] = useState(false);
  const [uploadMsg, setUploadMsg] = useState("");
  const [uploadErr, setUploadErr] = useState("");

  // Bank data form state
  const [showBankModal, setShowBankModal] = useState(false);
  const [bankAppId, setBankAppId] = useState(null);
  const [bankName, setBankName] = useState("");
  const [bankClabe, setBankClabe] = useState("");
  const [bankHolder, setBankHolder] = useState("");
  const [savingBank, setSavingBank] = useState(false);
  const [bankMsg, setBankMsg] = useState("");
  const [bankErr, setBankErr] = useState("");

  // Resumen de asignación para consulta
  const [constanciaData, setConstanciaData] = useState(null);
  const [constanciaLoading, setConstanciaLoading] = useState(false);
  const [constanciaError, setConstanciaError] = useState("");
  const [concluding, setConcluding] = useState(false);

  // Anexo 1 state
  const [anexoData, setAnexoData] = useState(null);
  const [anexoLoading, setAnexoLoading] = useState(false);

  async function viewAnexo1(appId) {
    setAnexoLoading(true);
    try {
      const data = await api(`/becas/solicitudes/${appId}/anexo1`);
      setAnexoData(data);
    } catch (err) {
      alert(err.message || "No se pudo obtener el formato Anexo 1");
    } finally {
      setAnexoLoading(false);
    }
  }

  const { data: banks } = useAsync(() => api("/becas/bancos"), []);

  const { data: applications, loading, error, refresh: refreshList } = useAsync(
    () => api("/becas/solicitudes"),
    []
  );

  const { data: notifications, loading: notifsLoading, refresh: refreshNotifs } = useAsync(
    () => api("/becas/notificaciones"),
    []
  );

  const {
    data: appDetail,
    loading: detailLoading,
    error: detailError,
    refresh: refreshDetail,
  } = useAsync(
    () => (selectedAppId ? api(`/becas/solicitudes/${selectedAppId}`) : Promise.resolve(null)),
    [selectedAppId]
  );

  async function handleUpload(e) {
    e.preventDefault();
    if (!uploadFile) {
      setUploadErr("Selecciona un archivo PDF para cargar.");
      return;
    }
    setUploading(true);
    setUploadErr("");
    setUploadMsg("");

    const formData = new FormData();
    formData.append("kind", uploadKind);
    formData.append("file", uploadFile);

    try {
      await api(`/becas/solicitudes/${selectedAppId}/documentos`, {
        method: "POST",
        body: formData,
      });
      setUploadMsg("Documento corregido y enviado a revisión.");
      setUploadFile(null);
      refreshDetail();
    } catch (err) {
      setUploadErr(err.message);
    } finally {
      setUploading(false);
    }
  }

  async function handleBankSave(e) {
    e.preventDefault();
    setSavingBank(true);
    setBankErr("");
    setBankMsg("");
    try {
      const res = await api(`/becas/solicitudes/${bankAppId}/datos-bancarios`, {
        method: "PUT",
        body: { bank_name: bankName, bank_clabe: bankClabe, bank_account_holder: bankHolder },
      });
      setBankMsg(`Datos guardados correctamente. Banco detectado: ${res.bank_name}`);
      refreshList();
      setTimeout(() => {
        setShowBankModal(false);
        setBankMsg("");
      }, 1800);
    } catch (err) {
      setBankErr(err.message);
    } finally {
      setSavingBank(false);
    }
  }

  async function viewConstancia(appId) {
    setConstanciaLoading(true);
    setConstanciaError("");
    setConstanciaData(null);
    try {
      const data = await api(`/becas/solicitudes/${appId}/constancia`);
      setConstanciaData(data);
    } catch (err) {
      setConstanciaError(err.message || "No se pudo consultar el resumen de asignación.");
    } finally {
      setConstanciaLoading(false);
    }
  }

  async function handleConclude(appId) {
    if (
      !window.confirm(
        "¿Confirmas la conclusión formal de este expediente de beca? Esta acción registra el cierre administrativo del ciclo."
      )
    )
      return;
    setConcluding(true);
    try {
      await api(`/becas/solicitudes/${appId}/concluir`, { method: "POST" });
      refreshList();
      if (selectedAppId === appId) refreshDetail();
    } catch (err) {
      alert(err.message || "Error al concluir expediente");
    } finally {
      setConcluding(false);
    }
  }

  const getStatusBadge = (status) => {
    const badgeColors = {
      recibida: "badge-enviada",
      revision: "badge-revision",
      aprobada: "badge-validado",
      rechazada: "badge-rechazado",
      renovada: "badge-validado",
      concluido: "badge-validado",
      concluida: "badge-validado",
    };
    const labels = {
      ...ESTADOS_BECA,
      concluido: "Expediente concluido",
      concluida: "Expediente concluido",
    };
    return (
      <span className={`badge ${badgeColors[status] || "badge-pendiente"}`}>
        {labels[status] || status}
      </span>
    );
  };

  const isStaff = ["administrador", "escolares", "evaluador"].includes(user?.role);

  return (
    <div>
      <div
        style={{
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          marginBottom: "16px",
          flexWrap: "wrap",
          gap: "12px",
        }}
      >
        <div>
          <h2 style={{ margin: "0 0 4px 0", fontSize: "1.25rem", color: "var(--brand)" }}>
            Seguimiento de mis solicitudes de beca
          </h2>
          <p style={{ margin: 0, fontSize: "0.875rem", color: "var(--muted)" }}>
            Consulta el estado de tu trámite, el resumen de asignación y los avisos del portal.
          </p>
        </div>
        <div style={{ display: "flex", gap: "8px", alignItems: "center" }}>
          <div className="tabs" style={{ display: "inline-flex", background: "var(--canvas)", padding: "3px", borderRadius: "var(--radius)" }}>
            <button
              type="button"
              className={`button ${activeTab === "solicitudes" ? "button-primary" : "button-ghost"}`}
              style={{ fontSize: "0.8125rem", padding: "6px 12px" }}
              onClick={() => setActiveTab("solicitudes")}
            >
              Mis Solicitudes ({applications?.length || 0})
            </button>
            <button
              type="button"
              className={`button ${activeTab === "notificaciones" ? "button-primary" : "button-ghost"}`}
              style={{ fontSize: "0.8125rem", padding: "6px 12px", display: "flex", alignItems: "center", gap: "6px" }}
              onClick={() => setActiveTab("notificaciones")}
            >
              <Bell size={14} /> Buzón ({notifications?.length || 0})
            </button>
          </div>
          <Link to="/becas" className="button button-primary">
            Ver convocatorias abiertas
          </Link>
        </div>
      </div>

      {/* TAB 1: SOLICITUDES */}
      {activeTab === "solicitudes" && (
        <>
          {loading && <p>Cargando tus solicitudes…</p>}
          {error && <Alert>{error}</Alert>}

          {!loading && (!applications || applications.length === 0) && (
            <div className="empty">
              <h2>No tienes solicitudes registradas</h2>
              <p>Explora las convocatorias vigentes y postúlate a una beca institucional.</p>
              <Link to="/becas" className="button button-primary" style={{ marginTop: "12px" }}>
                Explorar convocatorias
              </Link>
            </div>
          )}

          {applications && applications.length > 0 && (
            <div className="audit-table-wrapper">
              <table className="table" style={{ width: "100%", borderCollapse: "collapse" }}>
                <thead>
                  <tr style={{ background: "var(--canvas)", textAlign: "left", fontSize: "0.8125rem" }}>
                    <th style={{ padding: "10px 12px" }}>Folio</th>
                    <th style={{ padding: "10px 12px" }}>Convocatoria</th>
                    <th style={{ padding: "10px 12px" }}>Modalidad</th>
                    <th style={{ padding: "10px 12px" }}>Promedio</th>
                    <th style={{ padding: "10px 12px" }}>Estado</th>
                    <th style={{ padding: "10px 12px" }}>Fecha de registro</th>
                    <th style={{ padding: "10px 12px", textAlign: "right" }}>Acción</th>
                  </tr>
                </thead>
                <tbody>
                  {applications.map((app) => (
                    <tr key={app.id} style={{ borderTop: "1px solid var(--line)" }}>
                      <td style={{ padding: "12px", fontWeight: "700" }}>{app.folio}</td>
                      <td style={{ padding: "12px" }}>{app.call_title}</td>
                      <td style={{ padding: "12px" }}>
                        <span style={{ fontSize: "0.8125rem", color: "var(--muted)" }}>
                          {app.modalidad}
                        </span>
                      </td>
                      <td style={{ padding: "12px", fontWeight: "600" }}>{app.gpa.toFixed(1)}</td>
                      <td style={{ padding: "12px" }}>{getStatusBadge(app.status)}</td>
                      <td style={{ padding: "12px", fontSize: "0.8125rem" }}>{date(app.created_at)}</td>
                      <td
                        style={{
                          padding: "12px",
                          textAlign: "right",
                          display: "flex",
                          gap: "6px",
                          justifyContent: "flex-end",
                          alignItems: "center",
                        }}
                      >
                        {["aprobada", "renovada", "concluida"].includes(app.status) && (
                          <button
                            type="button"
                            className="button button-secondary"
                            style={{ fontSize: "0.8125rem", color: "var(--brand)" }}
                            onClick={() => viewConstancia(app.id)}
                          >
                            <Award size={14} /> Ver resumen
                          </button>
                        )}
                        {app.status === "aprobada" && !app.bank_clabe && (
                          <button
                            type="button"
                            className="button button-secondary"
                            style={{ fontSize: "0.8125rem" }}
                            onClick={() => {
                              setBankAppId(app.id);
                              setBankName("");
                              setBankClabe("");
                              setBankHolder("");
                              setBankErr("");
                              setBankMsg("");
                              setShowBankModal(true);
                            }}
                          >
                            <CreditCard size={14} /> Registrar CLABE
                          </button>
                        )}
                        <button
                          type="button"
                          className="button button-secondary"
                          onClick={() => setSelectedAppId(app.id)}
                        >
                          <Eye size={16} /> Ver expediente
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </>
      )}

      {/* TAB 2: BUZÓN DE NOTIFICACIONES */}
      {activeTab === "notificaciones" && (
        <div style={{ display: "flex", flexDirection: "column", gap: "12px" }}>
          {notifsLoading && <p>Cargando notificaciones institucionales…</p>}
          {!notifsLoading && (!notifications || notifications.length === 0) && (
            <div className="empty">
              <Bell size={32} style={{ color: "var(--muted)", marginBottom: "8px" }} />
              <h2>No tienes avisos pendientes</h2>
              <p>Las actualizaciones de dictamen, publicación de resultados y órdenes de cobro aparecerán aquí.</p>
            </div>
          )}
          {notifications &&
            notifications.map((n) => (
              <div
                key={n.id}
                style={{
                  background: "var(--surface)",
                  border: "1px solid var(--line)",
                  borderRadius: "var(--radius)",
                  padding: "16px",
                  display: "flex",
                  gap: "14px",
                  alignItems: "flex-start",
                }}
              >
                <div
                  style={{
                    width: "36px",
                    height: "36px",
                    borderRadius: "50%",
                    background: "var(--canvas)",
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "center",
                    color: "var(--brand)",
                    flexShrink: 0,
                  }}
                >
                  <Bell size={18} />
                </div>
                <div style={{ flex: 1 }}>
                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "baseline", marginBottom: "4px" }}>
                    <h3 style={{ margin: 0, fontSize: "0.9375rem", fontWeight: "700" }}>{n.title}</h3>
                    <small style={{ color: "var(--muted)", fontSize: "0.75rem" }}>{date(n.date, true)}</small>
                  </div>
                  <p style={{ margin: "0 0 8px 0", fontSize: "0.875rem", color: "var(--ink)" }}>{n.message}</p>
                  <span
                    className={`badge ${
                      n.type === "resultado"
                        ? "badge-validado"
                        : n.type === "pago"
                        ? "badge-enviada"
                        : "badge-revision"
                    }`}
                    style={{ fontSize: "0.6875rem" }}
                  >
                    {n.type === "resultado"
                      ? "Resultados publicados"
                      : n.type === "pago"
                      ? "Orden de pago"
                      : "Trámite institucional"}
                  </span>
                </div>
              </div>
            ))}
        </div>
      )}

      {/* Modal de Detalle de Solicitud */}
      {selectedAppId && (
        <Modal
          title={`Expediente: ${appDetail?.folio || "Cargando…"}`}
          onClose={() => {
            setSelectedAppId(null);
            setUploadMsg("");
            setUploadErr("");
          }}
        >
          {detailLoading && <p>Cargando información del expediente…</p>}
          {detailError && <Alert>{detailError}</Alert>}

          {appDetail && (
            <div style={{ display: "flex", flexDirection: "column", gap: "20px" }}>
              <div
                style={{
                  background: "var(--canvas)",
                  padding: "16px",
                  borderRadius: "var(--radius)",
                  display: "grid",
                  gridTemplateColumns: "repeat(auto-fit, minmax(200px, 1fr))",
                  gap: "12px",
                }}
              >
                <div>
                  <small style={{ color: "var(--muted)" }}>Convocatoria</small>
                  <p style={{ margin: "2px 0 0 0", fontWeight: "600" }}>{appDetail.call.title}</p>
                </div>
                <div>
                  <small style={{ color: "var(--muted)" }}>Estado de solicitud</small>
                  <div style={{ marginTop: "4px" }}>{getStatusBadge(appDetail.status)}</div>
                </div>
                <div>
                  <small style={{ color: "var(--muted)" }}>Monto asignado</small>
                  <p style={{ margin: "2px 0 0 0", fontWeight: "600", color: "var(--brand)" }}>
                    ${appDetail.call.amount.toLocaleString("es-MX")} MXN
                  </p>
                </div>
                <div>
                  <small style={{ color: "var(--muted)" }}>Promedio registrado</small>
                  <p style={{ margin: "2px 0 0 0", fontWeight: "600" }}>{appDetail.gpa.toFixed(1)}</p>
                </div>
                <div>
                  <small style={{ color: "var(--muted)" }}>Sistema y Nivel</small>
                  <p style={{ margin: "2px 0 0 0", fontWeight: "600" }}>
                    {appDetail.study_system === "mixto" ? "Mixto (Híbrido)" : "Presencial"}
                    {appDetail.study_level ? ` · ${appDetail.study_level}` : ""}
                  </p>
                </div>
                {appDetail.student_percentage != null && (
                  <div>
                    <small style={{ color: "var(--muted)" }}>Esquema de beca (dictamen)</small>
                    <p style={{ margin: "2px 0 0 0", fontWeight: "700", color: "var(--brand)" }}>
                      Pagas {appDetail.student_percentage}% (Condonación: {appDetail.discount_percentage}%)
                      {appDetail.assigned_amount != null ? ` · $${Number(appDetail.assigned_amount).toLocaleString("es-MX")} MXN` : ""}
                    </p>
                  </div>
                )}
              </div>

              {/* Resumen disponible tras el dictamen favorable */}
              {["aprobada", "renovada", "concluida"].includes(appDetail.status) && (
                <div
                  style={{
                    background: "var(--surface)",
                    padding: "12px 16px",
                    borderRadius: "var(--radius)",
                    border: "1px solid var(--gold)",
                    display: "flex",
                    justifyContent: "space-between",
                    alignItems: "center",
                  }}
                >
                  <div style={{ display: "flex", alignItems: "center", gap: "10px" }}>
                    <Award size={20} color="var(--gold)" />
                    <div>
                      <strong style={{ fontSize: "0.875rem" }}>Resumen de asignación</strong>
                      <p style={{ margin: 0, fontSize: "0.75rem", color: "var(--muted)" }}>
                        Consulta los datos registrados de tu dictamen. No es una constancia oficial.
                      </p>
                    </div>
                  </div>
                  <button
                    type="button"
                    className="button button-primary"
                    style={{ fontSize: "0.8125rem" }}
                    onClick={() => viewConstancia(appDetail.id)}
                  >
                    Ver resumen
                  </button>
                </div>
              )}

              {/* Botón de Anexo 1 si es Escasos Recursos */}
              {appDetail.call.modalidad === "escasos_recursos" && (
                <div
                  style={{
                    background: "#fefcf6",
                    padding: "12px 16px",
                    borderRadius: "var(--radius)",
                    border: "1px solid var(--gold)",
                    display: "flex",
                    justifyContent: "space-between",
                    alignItems: "center",
                    flexWrap: "wrap",
                    gap: "8px",
                  }}
                >
                  <div style={{ display: "flex", alignItems: "center", gap: "10px" }}>
                    <Printer size={20} color="var(--gold)" />
                    <div>
                      <strong style={{ fontSize: "0.875rem" }}>Anexo 1: Carta bajo protesta de decir verdad</strong>
                      <p style={{ margin: 0, fontSize: "0.75rem", color: "var(--muted)" }}>
                        Revisa el formato prellenado antes de firmarlo y adjuntarlo escaneado.
                      </p>
                    </div>
                  </div>
                  <button
                    type="button"
                    className="button button-secondary"
                    style={{ fontSize: "0.8125rem" }}
                    onClick={() => viewAnexo1(appDetail.id)}
                  >
                    Ver / Imprimir Anexo 1
                  </button>
                </div>
              )}

              {/* Datos bancarios registrados */}
              {appDetail.bank_clabe && (
                <div
                  style={{
                    background: "var(--canvas)",
                    padding: "12px 16px",
                    borderRadius: "var(--radius)",
                    display: "flex",
                    gap: "12px",
                    alignItems: "center",
                    border: "1px solid var(--line)",
                  }}
                >
                  <Building2 size={18} color="var(--green)" />
                  <div>
                    <small style={{ color: "var(--muted)" }}>Datos bancarios registrados para dispersión</small>
                    <p style={{ margin: "2px 0 0 0", fontWeight: "600" }}>
                      {appDetail.bank_name} — CLABE: {appDetail.bank_clabe}
                    </p>
                    <small style={{ color: "var(--muted)" }}>Titular: {appDetail.bank_account_holder}</small>
                  </div>
                </div>
              )}

              {/* Buzón de avisos / Observaciones del comité */}
              {appDetail.committee_notes && (
                <div
                  style={{
                    border: "1px solid var(--gold)",
                    background: "#fefcf6",
                    padding: "12px 16px",
                    borderRadius: "var(--radius)",
                  }}
                >
                  <div style={{ display: "flex", alignItems: "center", gap: "8px", color: "var(--brand)" }}>
                    <MessageSquare size={18} />
                    <strong>Observación del Comité Evaluador:</strong>
                  </div>
                  <p style={{ margin: "6px 0 0 0", fontSize: "0.875rem", color: "var(--ink)" }}>
                    {appDetail.committee_notes}
                  </p>
                </div>
              )}

              {/* Timeline de Seguimiento */}
              <div>
                <h4 style={{ margin: "0 0 12px 0" }}>Línea de tiempo del trámite</h4>
                <div className="timeline-becas">
                  <div className="timeline-item">
                    <strong>1. Solicitud recibida</strong>
                    <p style={{ margin: "2px 0 0 0", fontSize: "0.8125rem", color: "var(--muted)" }}>
                      Folio {appDetail.folio} registrado en plataforma UTO el {date(appDetail.created_at, true)}.
                    </p>
                  </div>
                  <div className="timeline-item">
                    <strong>2. Validación socioeconómica y académica</strong>
                    <p style={{ margin: "2px 0 0 0", fontSize: "0.8125rem", color: "var(--muted)" }}>
                      {appDetail.socioeconomic
                        ? `Índice de vulnerabilidad evaluado: ${appDetail.socioeconomic.vulnerability_score} pts.`
                        : "Pendiente de captura del estudio socioeconómico digital."}
                    </p>
                  </div>
                  <div className="timeline-item">
                    <strong>3. Dictaminación por comité</strong>
                    <p style={{ margin: "2px 0 0 0", fontSize: "0.8125rem", color: "var(--muted)" }}>
                      {appDetail.status === "recibida" && "En espera de turno de sesión de comité."}
                      {appDetail.status === "revision" && "Comité revisando documentos y promedio."}
                      {appDetail.status === "aprobada" && "Beca formalmente autorizada para dispersión."}
                      {appDetail.status === "renovada" && "Beca renovada formalmente para el cuatrimestre."}
                      {appDetail.status === "concluido" && "Ciclo de beca formalmente concluido."}
                      {appDetail.status === "rechazada" && "Solicitud no aprobada según criterios de la convocatoria."}
                    </p>
                  </div>
                </div>
              </div>

              {/* Carga y Gestión de Documentos */}
              <div>
                <h4 style={{ margin: "0 0 8px 0" }}>Documentación del expediente</h4>
                {(() => {
                  const rejectedDocs = (appDetail.documents || []).filter((d) => d.status === "rechazado");
                  const canEditDocs = Boolean(appDetail.allow_doc_edit) && rejectedDocs.length > 0 && ["recibida", "revision"].includes(appDetail.status);
                  const allowedKinds = DOCUMENTOS_BECA.filter((d) => rejectedDocs.some((r) => r.kind === d.id));
                  const effectiveKind = allowedKinds.some((k) => k.id === uploadKind)
                    ? uploadKind
                    : allowedKinds[0]?.id || "";

                  return (
                    <>
                      {canEditDocs ? (
                        <div style={{ background: "#fef2f2", border: "1px solid #fecaca", padding: "12px", borderRadius: "var(--radius)", marginBottom: "14px" }}>
                          <p style={{ margin: "0 0 8px 0", fontSize: "0.8125rem", color: "#991b1b", fontWeight: "600" }}>
                            Tienes observaciones negativas autorizadas para corrección. Sube únicamente el archivo PDF corregido (máx. 10 MB):
                          </p>
                          {uploadMsg && <div className="alert success">{uploadMsg}</div>}
                          {uploadErr && <Alert>{uploadErr}</Alert>}
                          <form
                            onSubmit={(e) => {
                              e.preventDefault();
                              if (effectiveKind && effectiveKind !== uploadKind) setUploadKind(effectiveKind);
                              if (!uploadFile) {
                                setUploadErr("Selecciona un archivo PDF para cargar.");
                                return;
                              }
                              setUploading(true);
                              setUploadErr("");
                              setUploadMsg("");
                              const formData = new FormData();
                              formData.append("kind", effectiveKind);
                              formData.append("file", uploadFile);
                              api(`/becas/solicitudes/${selectedAppId}/documentos`, { method: "POST", body: formData })
                                .then(() => {
                                  setUploadMsg("Documento corregido y enviado a revisión.");
                                  setUploadFile(null);
                                  refreshDetail();
                                })
                                .catch((err) => setUploadErr(err.message))
                                .finally(() => setUploading(false));
                            }}
                            style={{ display: "flex", gap: "8px", flexWrap: "wrap", alignItems: "center" }}
                          >
                            <select
                              value={effectiveKind}
                              onChange={(e) => setUploadKind(e.target.value)}
                              style={{ padding: "8px", borderRadius: "var(--radius)", border: "1px solid var(--line)" }}
                            >
                              {allowedKinds.map((d) => (
                                <option key={d.id} value={d.id}>
                                  {d.name}
                                </option>
                              ))}
                            </select>

                            <input
                              type="file"
                              accept=".pdf"
                              onChange={(e) => setUploadFile(e.target.files[0])}
                              style={{ padding: "6px" }}
                            />

                            <BusyButton busy={uploading} busyText="Subiendo…" type="submit" className="button button-primary">
                              <Upload size={16} /> Reemplazar documento
                            </BusyButton>
                          </form>
                        </div>
                      ) : (
                        <p style={{ margin: "0 0 12px 0", fontSize: "0.8125rem", color: "var(--muted)" }}>
                          {rejectedDocs.length > 0
                            ? "Tienes observaciones pendientes de autorización por parte de la responsable de Becas para modificar tus documentos."
                            : "Tu documentación se encuentra recibida o validada sin observaciones pendientes; no es necesario ni está permitido modificar archivos."}
                        </p>
                      )}

                      {/* Lista de documentos adjuntos */}
                      <div style={{ display: "flex", flexDirection: "column", gap: "8px" }}>
                        {appDetail.documents.length === 0 ? (
                          <p style={{ margin: 0, fontSize: "0.8125rem", color: "var(--muted)" }}>
                            No se adjuntaron documentos en esta modalidad (validación interna).
                          </p>
                        ) : (
                          appDetail.documents.map((uploaded) => {
                            const tipo = DOCUMENTOS_BECA.find((d) => d.id === uploaded.kind);
                            return (
                              <div
                                key={uploaded.id}
                                style={{
                                  display: "flex",
                                  alignItems: "center",
                                  justifyContent: "space-between",
                                  padding: "10px 14px",
                                  border: "1px solid var(--line)",
                                  borderRadius: "var(--radius)",
                                  background: uploaded.status === "rechazado" ? "#fef2f2" : "var(--surface)",
                                  gap: "10px",
                                  flexWrap: "wrap",
                                }}
                              >
                                <div style={{ display: "flex", alignItems: "center", gap: "10px" }}>
                                  <FileText size={18} color={uploaded.status === "validado" ? "var(--green)" : uploaded.status === "rechazado" ? "#b91c1c" : "var(--muted)"} />
                                  <div>
                                    <p style={{ margin: 0, fontWeight: "600", fontSize: "0.875rem" }}>
                                      {tipo?.name || uploaded.kind}
                                      <span
                                        className={`badge ${uploaded.status === "validado" ? "badge-validado" : uploaded.status === "rechazado" ? "badge-rechazado" : "badge-revision"}`}
                                        style={{ marginLeft: "8px", fontSize: "0.6875rem" }}
                                      >
                                        {uploaded.status === "validado" ? "Validado" : uploaded.status === "rechazado" ? "Con observación" : "En revisión"}
                                      </span>
                                    </p>
                                    <small style={{ color: "var(--muted)" }}>
                                      {uploaded.name} ({(uploaded.size / 1024).toFixed(0)} KB)
                                    </small>
                                    {uploaded.note && (
                                      <small style={{ display: "block", color: "#991b1b", marginTop: "2px" }}>
                                        Observación de Becas: {uploaded.note}
                                      </small>
                                    )}
                                  </div>
                                </div>

                                <a
                                  href={`/api/v1/becas/solicitudes/${appDetail.id}/documentos/${uploaded.id}`}
                                  target="_blank"
                                  rel="noreferrer"
                                  className="button button-secondary"
                                  style={{ padding: "4px 8px", fontSize: "0.75rem" }}
                                >
                                  Descargar
                                </a>
                              </div>
                            );
                          })
                        )}
                      </div>
                    </>
                  );
                })()}
              </div>

              {/* Botones de acción inferior */}
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "12px", borderTop: "1px solid var(--line)", paddingTop: "14px" }}>
                <div>
                  {isStaff && ["aprobada", "renovada"].includes(appDetail.status) && (
                    <BusyButton
                      type="button"
                      className="button button-secondary"
                      style={{ color: "var(--ink)", borderColor: "var(--brand)" }}
                      busy={concluding}
                      busyText="Concluyendo…"
                      onClick={() => handleConclude(appDetail.id)}
                    >
                      <CheckCircle size={16} /> Concluir formalmente expediente
                    </BusyButton>
                  )}
                </div>
                <button
                  type="button"
                  className="button button-secondary"
                  onClick={() => setSelectedAppId(null)}
                >
                  Cerrar
                </button>
              </div>
            </div>
          )}
        </Modal>
      )}

      {/* Resumen interno, sin formato de constancia oficial */}
      {(constanciaData || constanciaLoading || constanciaError) && (
        <Modal title="Resumen de asignación de beca" onClose={() => { setConstanciaData(null); setConstanciaError(""); }}>
          {constanciaLoading && <p>Consultando el resumen…</p>}
          {constanciaError && <Alert>{constanciaError}</Alert>}
          {constanciaData && (
            <div style={{ display: "grid", gap: "14px" }}>
              <p className="work-help">{constanciaData.notice}</p>
              <dl style={{ display: "grid", gap: "10px", margin: 0 }}>
                <div><dt>Folio de solicitud</dt><dd>{constanciaData.application_folio}</dd></div>
                <div><dt>Estado</dt><dd>{ESTADOS_BECA[constanciaData.status] || constanciaData.status}</dd></div>
                <div><dt>Estudiante</dt><dd>{constanciaData.student_name}</dd></div>
                <div><dt>Convocatoria</dt><dd>{constanciaData.call_title}</dd></div>
                <div><dt>Programa y cuatrimestre</dt><dd>{constanciaData.major} · {constanciaData.term}</dd></div>
                {constanciaData.decision_date && (
                  <div><dt>Fecha de dictamen registrada</dt><dd>{date(constanciaData.decision_date, true)}</dd></div>
                )}
                {constanciaData.agreement && (
                  <div><dt>Acuerdo registrado</dt><dd>{constanciaData.agreement}</dd></div>
                )}
                {constanciaData.student_percentage != null && (
                  <div><dt>Porcentaje de aportación</dt><dd>{constanciaData.student_percentage}%</dd></div>
                )}
                {constanciaData.payment_order && (
                  <div><dt>Orden interna</dt><dd>{constanciaData.payment_order.folio} · ${constanciaData.payment_order.amount.toLocaleString("es-MX")} MXN</dd></div>
                )}
              </dl>
              <button type="button" className="button button-secondary" onClick={() => setConstanciaData(null)}>Cerrar</button>
            </div>
          )}
        </Modal>
      )}

      {/* Modal de Datos Bancarios */}
      {showBankModal && (
        <Modal title="Datos Bancarios para Dispersión" onClose={() => setShowBankModal(false)}>
          <form onSubmit={handleBankSave} style={{ display: "flex", flexDirection: "column", gap: "16px" }}>
            <p style={{ margin: 0, fontSize: "0.875rem", color: "var(--muted)" }}>
              Tesorería podrá consultar estos datos si registra una operación externa. Captura la CLABE de 18 dígitos de tu cuenta.
            </p>
            {bankMsg && <div className="alert success">{bankMsg}</div>}
            {bankErr && <Alert>{bankErr}</Alert>}
            <div className="field">
              <label>Banco *</label>
              <select
                required
                value={bankName}
                onChange={(e) => setBankName(e.target.value)}
                style={{ padding: "8px", borderRadius: "var(--radius)", border: "1px solid var(--line)" }}
              >
                <option value="">Selecciona tu banco…</option>
                {(banks || []).map((b) => (
                  <option key={b.id} value={b.name}>{b.name}</option>
                ))}
              </select>
            </div>
            <Field
              label="CLABE Interbancaria (18 dígitos) *"
              required
              maxLength={18}
              value={bankClabe}
              onChange={(e) => setBankClabe(e.target.value.replace(/\D/g, ""))}
              placeholder="18 dígitos numéricos"
              hint="La misma que usas para recibir transferencias SPEI."
            />
            <Field
              label="Nombre del titular de la cuenta *"
              required
              value={bankHolder}
              onChange={(e) => setBankHolder(e.target.value)}
              placeholder="Tal como aparece en tu estado de cuenta"
            />
            <div style={{ display: "flex", justifyContent: "flex-end", gap: "8px" }}>
              <button
                type="button"
                className="button button-secondary"
                onClick={() => setShowBankModal(false)}
              >
                Cancelar
              </button>
              <BusyButton
                busy={savingBank}
                busyText="Guardando…"
                type="submit"
                className="button button-primary"
              >
                <CreditCard size={16} /> Guardar datos bancarios
              </BusyButton>
            </div>
          </form>
        </Modal>
      )}

      {anexoData && (
        <Anexo1Modal data={anexoData} onClose={() => setAnexoData(null)} />
      )}
    </div>
  );
}
