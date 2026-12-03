
"""
Pruebas de rendimiento del Sistema Universitario UTO.

Servidor exclusivo: http://127.0.0.1:8001
Usuarios ficticios disponibles: 1200
"""

from queue import Empty, Queue

from locust import HttpUser, task, between, events
from locust.exception import StopUser


TOTAL_STUDENTS = 1200
PASSWORD = "Carga-UTO-2026!"

EVD = "/api/v1/evaluacion-docente"

SAFE_HOST = "http://127.0.0.1:8001"

available_students = Queue()


@events.test_start.add_listener
def prepare_students(environment, **kwargs):

    if (environment.host or SAFE_HOST).rstrip("/") != SAFE_HOST:
        raise RuntimeError(
            "Servidor incorrecto. Utiliza el puerto 8001."
        )

    while not available_students.empty():
        available_students.get_nowait()

    for number in range(1, TOTAL_STUDENTS + 1):
        available_students.put(number)

    print("1200 cuentas de rendimiento disponibles.")


class StudentUser(HttpUser):

    host = SAFE_HOST
    wait_time = between(2, 5)

    def on_start(self):

        if self.host.rstrip("/") != SAFE_HOST:
            raise StopUser()

        self.student_number = None
        self.assignment_id = None

        try:
            self.student_number = (
                available_students.get_nowait()
            )
        except Empty:
            raise StopUser()

        self.email = (
            f"alumno{self.student_number:04d}@test.local"
        )

        with self.client.post(
            "/api/v1/auth/login",
            json={
                "email": self.email,
                "password": PASSWORD,
            },
            name="01 - Inicio de sesión",
            catch_response=True,
            timeout=30,
        ) as response:

            if response.status_code != 200:
                response.failure(
                    f"Error de autenticación: "
                    f"{response.status_code}"
                )
                raise StopUser()

            try:
                csrf = response.json()["csrf"]

                self.client.headers.update({
                    "X-CSRF-Token": csrf
                })

            except (KeyError, ValueError):
                response.failure(
                    "Respuesta de autenticación inválida."
                )
                raise StopUser()

            response.success()

        self.load_assignments()

    @task(3)
    def load_assignments(self):

        with self.client.get(
            f"{EVD}/asignaciones",
            name="02 - Consultar asignaciones",
            catch_response=True,
            timeout=30,
        ) as response:

            if response.status_code != 200:
                response.failure(
                    f"Error HTTP {response.status_code}"
                )
                return

            try:

                assignments = response.json()

                if not isinstance(assignments, list):
                    response.failure(
                        "Formato de asignaciones inválido."
                    )
                    return

                if not assignments:
                    response.failure(
                        "Estudiante sin evaluaciones."
                    )
                    return

                self.assignment_id = assignments[0]["id"]

                response.success()

            except (KeyError, ValueError, TypeError):
                response.failure(
                    "Respuesta de asignaciones inválida."
                )

    @task(2)
    def open_evaluation(self):

        if self.assignment_id is None:
            return

        with self.client.get(
            f"{EVD}/asignaciones/{self.assignment_id}",
            name="03 - Abrir evaluación",
            catch_response=True,
            timeout=30,
        ) as response:

            if response.status_code == 200:
                response.success()
            else:
                response.failure(
                    f"Error HTTP {response.status_code}"
                )

    def on_stop(self):

        if self.student_number is not None:
            available_students.put(
                self.student_number
            )
