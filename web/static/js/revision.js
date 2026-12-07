(function () {
    const MOTIVOS = {
        muy_pequeno: "Rostro muy pequeño",
        borroso: "Borroso",
        oscuro: "Muy oscuro",
        sobreexpuesto: "Sobreexpuesto",
        sin_puntos: "Sin puntos faciales",
        sin_huella: "Sin huella facial",
    };

    const panelPerdidos = document.getElementById("panel-datos-perdidos");
    const btnVolverMapear = document.getElementById("btn-volver-mapear");
    const progresoRemapeo = document.getElementById("progreso-remapeo");
    const mensajeError = document.getElementById("mensaje-error");

    function mostrarError(texto) {
        mensajeError.textContent = texto;
        mensajeError.classList.remove("oculto");
    }

    function mostrarDatosPerdidos() {
        panelPerdidos.classList.remove("oculto");
    }

    function crearTarjetaFoto(foto) {
        const tarjeta = document.createElement("div");
        tarjeta.className = "tarjeta-foto";

        const nombre = document.createElement("p");
        nombre.className = "nombre-foto";
        nombre.textContent = foto.ruta_relativa;
        tarjeta.appendChild(nombre);

        if (foto.estado === "error" || foto.estado === "sin_rostro") {
            const detalle = document.createElement("p");
            detalle.className = "motivo rostro-fallido";
            detalle.textContent =
                foto.estado === "sin_rostro"
                    ? "No se detectaron rostros"
                    : `Error: ${foto.motivo || "No se pudo abrir"}`;
            tarjeta.appendChild(detalle);
            return tarjeta;
        }

        const contMiniaturas = document.createElement("div");
        contMiniaturas.className = "miniaturas";

        for (const rostro of foto.rostros) {
            const item = document.createElement("div");
            item.className =
                rostro.estado === "fallido"
                    ? "rostro-item rostro-fallido"
                    : "rostro-item";

            const img = document.createElement("img");
            img.src = rostro.miniatura_url;
            img.alt = foto.ruta_relativa;
            item.appendChild(img);

            if (rostro.estado === "fallido") {
                const span = document.createElement("span");
                span.className = "motivo";
                span.textContent = MOTIVOS[rostro.motivo] || rostro.motivo || "Fallido";
                item.appendChild(span);
            } else if (rostro.aviso === "sin_puntos") {
                const span = document.createElement("span");
                span.className = "aviso-rostro";
                span.textContent = "sin puntos";
                item.appendChild(span);
            } else if (rostro.aviso === "duplicado") {
                const span = document.createElement("span");
                span.className = "aviso-rostro";
                span.textContent = "duplicado (excluido)";
                item.appendChild(span);
            }

            contMiniaturas.appendChild(item);
        }

        tarjeta.appendChild(contMiniaturas);
        return tarjeta;
    }

    function renderLista(contenedor, fotos) {
        while (contenedor.firstChild) {
            contenedor.removeChild(contenedor.firstChild);
        }
        for (const foto of fotos) {
            contenedor.appendChild(crearTarjetaFoto(foto));
        }
    }

    async function cargarRevision() {
        const { ok, datos } = await window.pedirJSON("/api/revision");
        if (!ok) {
            if (datos.codigo === "datos_perdidos") {
                mostrarDatosPerdidos();
                return;
            }
            mostrarError(datos.error || "No se pudo cargar la revisión.");
            return;
        }

        const r = datos.resumen;
        document.getElementById("resumen-texto").textContent =
            `Total: ${r.total} fotos | Correctas: ${r.bien} | Grupales fallidas: ${r.fallidas_grupales} | Individuales fallidas: ${r.fallidas_individuales} | Sin rostro o error: ${r.sin_rostro_o_error}`;

        document.getElementById("conteo-bien").textContent = String(r.bien);
        document.getElementById("conteo-grupales").textContent = String(r.fallidas_grupales);
        document.getElementById("conteo-individuales").textContent = String(r.fallidas_individuales);
        document.getElementById("conteo-sin-rostro").textContent = String(r.sin_rostro_o_error);

        renderLista(document.getElementById("lista-bien"), datos.bien);
        renderLista(document.getElementById("lista-grupales"), datos.fallidas_grupales);
        renderLista(document.getElementById("lista-individuales"), datos.fallidas_individuales);
        renderLista(document.getElementById("lista-sin-rostro"), datos.sin_rostro_o_error);
    }

    document
        .getElementById("btn-continuar-comparacion")
        .addEventListener("click", async () => {
            const { ok, datos } = await window.pedirJSON("/api/comparacion/iniciar", {
                method: "POST",
            });
            if (!ok) {
                if (datos.codigo === "datos_perdidos") {
                    mostrarDatosPerdidos();
                    return;
                }
                mostrarError(datos.error || "No se pudo iniciar la comparación.");
                return;
            }
            window.location.href = "/final";
        });

    btnVolverMapear.addEventListener("click", async () => {
        btnVolverMapear.disabled = true;
        const reinicio = await window.pedirJSON("/api/instancia/reiniciar-mapeo", {
            method: "POST",
        });
        if (!reinicio.ok) {
            mostrarError(reinicio.datos.error || "No se pudo reiniciar el mapeo.");
            btnVolverMapear.disabled = false;
            return;
        }
        const inicio = await window.pedirJSON("/api/mapeo/iniciar", { method: "POST" });
        if (!inicio.ok) {
            mostrarError(inicio.datos.error || "No se pudo relanzar el mapeo.");
            btnVolverMapear.disabled = false;
            return;
        }
        progresoRemapeo.classList.remove("oculto");
        const timer = setInterval(async () => {
            const est = await window.pedirJSON("/api/mapeo/estado");
            if (!est.ok) {
                clearInterval(timer);
                mostrarError(est.datos.error || "Error consultando el mapeo.");
                return;
            }
            progresoRemapeo.textContent =
                `${est.datos.hechas || 0} / ${est.datos.total || 0} fotos procesadas`;
            if (est.datos.error) {
                clearInterval(timer);
                mostrarError(est.datos.error);
            } else if (est.datos.terminado) {
                clearInterval(timer);
                window.location.reload();
            }
        }, 400);
    });

    cargarRevision();
})();
