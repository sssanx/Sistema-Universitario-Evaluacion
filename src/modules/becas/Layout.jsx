import { NavLink, Outlet } from "react-router-dom";
import { useAuth } from "../../app/Auth";

export default function BecasLayout() {
  const { user } = useAuth();
  const role = user?.role || "estudiante";

  let links = [];

  if (role === "estudiante") {
    links = [
      ["/becas", "Convocatorias"],
      ["/becas/solicitudes", "Mis solicitudes"],
      ["/becas/socioeconomico", "Estudio socioeconómico"],
      ["/becas/renovacion", "Renovación"],
      ["/becas/ordenes-cobro", "Órdenes de cobro"],
    ];
  } else if (role === "escolares" || role === "evaluador") {
    // La responsable de Becas (evaluador / escolares) concentra la gestión completa excepto emitir/validar cobros
    links = [
      ["/becas", "Catálogo"],
      ["/becas/admin-convocatorias", "Convocatorias y reglas"],
      ["/becas/dictamen", "Dictaminación y revisión"],
      ["/becas/renovacion", "Renovaciones"],
      ["/becas/ordenes-cobro", "Órdenes de cobro (Copia)"],
      ["/becas/dashboard", "Gráficas y reportes"],
    ];
  } else if (role === "tesoreria") {
    links = [
      ["/becas/ordenes-cobro", "Órdenes de cobro"],
    ];
  } else if (role === "auditor") {
    links = [
      ["/becas/dashboard", "Tablero y auditoría"],
      ["/becas/ordenes-cobro", "Órdenes de cobro"],
    ];
  } else {
    // administrador u otros roles directivos
    links = [
      ["/becas", "Catálogo"],
      ["/becas/admin-convocatorias", "Convocatorias y reglas"],
      ["/becas/dictamen", "Dictaminación"],
      ["/becas/ordenes-cobro", "Órdenes de cobro"],
      ["/becas/renovacion", "Renovaciones"],
      ["/becas/dashboard", "Tablero y auditoría"],
    ];
  }

  return (
    <div className="container module-layout">
      <header className="module-header">
        <div className="module-identity">
          <span>02 /</span>
          <strong>Gestión de becas</strong>
        </div>
        <nav className="module-nav" aria-label="Gestión de becas">
          {links.map(([to, label]) => (
            <NavLink key={to} to={to} end>
              {label}
            </NavLink>
          ))}
        </nav>
      </header>
      <section className="module-content">
        <Outlet />
      </section>
    </div>
  );
}
