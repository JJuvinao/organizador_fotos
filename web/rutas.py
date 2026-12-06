"""Aplicación web Flask: solo orquestación y vistas, sin lógica de rostros."""

from pathlib import Path
import threading
from flask import Flask, jsonify, render_template, request

from organizador.instancia import (
    Instancia,
    RutaConContenido,
    RutaInvalida,
    validar_ruta,
)
from organizador.mapeo.mapeador import mapear_instancia


def crear_app() -> Flask:
    """Crea y configura la aplicación Flask."""
    app = Flask(__name__, template_folder="templates", static_folder="static")

    estado_app = {
        "instancia": None,
        "mapeo": {
            "hechas": 0,
            "total": 0,
            "terminado": False,
            "error": None,
            "en_curso": False,
        },
        "lock": threading.Lock(),
    }
    app.config["ESTADO_APP"] = estado_app

    @app.get("/")
    def inicio():
        return render_template("inicio.html")

    @app.post("/api/instancia")
    def api_crear_instancia():
        datos = request.get_json(silent=True)
        if not isinstance(datos, dict):
            return jsonify({"error": "JSON inválido."}), 400

        originales_str = datos.get("originales")
        ruta_str = datos.get("ruta")
        continuar = bool(datos.get("continuar", False))

        if not isinstance(originales_str, str) or not originales_str.strip():
            return jsonify({"error": "Falta la ruta de fotos originales."}), 400
        if not isinstance(ruta_str, str) or not ruta_str.strip():
            return jsonify({"error": "Falta la ruta de la instancia."}), 400

        originales = Path(originales_str.strip())
        if not originales.is_dir():
            return jsonify({"error": "La carpeta de fotos originales no existe."}), 400

        ruta = Path(ruta_str.strip())
        try:
            inst = Instancia.crear(originales, ruta, continuar_con_contenido=continuar)
        except RutaConContenido as exc:
            return jsonify({"estado": "con_contenido", "error": str(exc)}), 409
        except RutaInvalida as exc:
            estado_ruta = validar_ruta(originales, ruta)
            if estado_ruta == "instancia_existente":
                return jsonify({"estado": estado_ruta, "error": str(exc)}), 409
            return jsonify({"estado": estado_ruta, "error": str(exc)}), 400

        with estado_app["lock"]:
            estado_app["instancia"] = inst
            estado_app["mapeo"] = {
                "hechas": 0,
                "total": 0,
                "terminado": False,
                "error": None,
                "en_curso": False,
            }

        return jsonify({"estado": inst.estado(), "ruta": str(inst.ruta)}), 200

    @app.post("/api/instancia/abrir")
    def api_abrir_instancia():
        datos = request.get_json(silent=True)
        if not isinstance(datos, dict):
            return jsonify({"error": "JSON inválido."}), 400

        ruta_str = datos.get("ruta")
        if not isinstance(ruta_str, str) or not ruta_str.strip():
            return jsonify({"error": "Falta la ruta de la instancia."}), 400

        try:
            inst = Instancia.abrir(Path(ruta_str.strip()))
        except (RutaInvalida, OSError) as exc:
            return jsonify({"error": str(exc)}), 400

        with estado_app["lock"]:
            estado_app["instancia"] = inst
            estado_app["mapeo"] = {
                "hechas": 0,
                "total": 0,
                "terminado": inst.estado() in ("mapeada", "comparada", "organizada", "terminada"),
                "error": None,
                "en_curso": False,
            }

        return jsonify({"estado": inst.estado(), "ruta": str(inst.ruta)}), 200

    @app.post("/api/mapeo/iniciar")
    def api_iniciar_mapeo():
        with estado_app["lock"]:
            inst: Instancia | None = estado_app["instancia"]
            if inst is None:
                return jsonify({"error": "No hay ninguna instancia abierta."}), 400
            if estado_app["mapeo"]["en_curso"]:
                return jsonify({"iniciado": True}), 202
            estado_app["mapeo"] = {
                "hechas": 0,
                "total": 0,
                "terminado": False,
                "error": None,
                "en_curso": True,
            }

        def _progreso(hechas: int, total: int) -> None:
            with estado_app["lock"]:
                estado_app["mapeo"]["hechas"] = hechas
                estado_app["mapeo"]["total"] = total

        def _trabajador() -> None:
            try:
                mapear_instancia(inst, progreso=_progreso)
                with estado_app["lock"]:
                    estado_app["mapeo"]["terminado"] = True
                    estado_app["mapeo"]["en_curso"] = False
            except Exception as exc:
                with estado_app["lock"]:
                    estado_app["mapeo"]["error"] = str(exc)
                    estado_app["mapeo"]["terminado"] = True
                    estado_app["mapeo"]["en_curso"] = False

        hilo = threading.Thread(target=_trabajador, daemon=True)
        hilo.start()
        return jsonify({"iniciado": True}), 202

    @app.get("/api/mapeo/estado")
    def api_estado_mapeo():
        with estado_app["lock"]:
            m = estado_app["mapeo"]
            return jsonify({
                "hechas": m["hechas"],
                "total": m["total"],
                "terminado": m["terminado"],
                "error": m["error"],
            }), 200

    return app
