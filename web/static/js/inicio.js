(function () {
    const inputOriginales = document.getElementById("originales");
    const inputRuta = document.getElementById("ruta-instancia");
    const btnCrear = document.getElementById("btn-crear");
    const btnAbrir = document.getElementById("btn-abrir");
    const avisoContenido = document.getElementById("aviso-contenido");
    const btnCambiarRuta = document.getElementById("btn-cambiar-ruta");
    const btnContinuar = document.getElementById("btn-continuar");
    const panelProgreso = document.getElementById("panel-progreso");
    const barraProgreso = document.getElementById("barra-progreso");
    const textoProgreso = document.getElementById("texto-progreso");
    const mensajeError = document.getElementById("mensaje-error");

    function mostrarError(texto) {
        mensajeError.textContent = texto;
        mensajeError.classList.remove("oculto");
    }

    function limpiarError() {
        mensajeError.textContent = "";
        mensajeError.classList.add("oculto");
    }

    async function iniciarMapeo() {
        panelProgreso.classList.remove("oculto");
        const resp = await fetch("/api/mapeo/iniciar", { method: "POST" });
        if (!resp.ok) {
            const err = await resp.json();
            mostrarError(err.error || "No se pudo iniciar el mapeo.");
            return;
        }
        const timer = setInterval(async () => {
            const estResp = await fetch("/api/mapeo/estado");
            const est = await estResp.json();
            const total = est.total || 0;
            const hechas = est.hechas || 0;
            barraProgreso.max = total > 0 ? total : 1;
            barraProgreso.value = hechas;
            textoProgreso.textContent = `${hechas} / ${total} fotos procesadas`;

            if (est.error) {
                clearInterval(timer);
                mostrarError(est.error);
            } else if (est.terminado) {
                clearInterval(timer);
                window.location.href = "/revision";
            }
        }, 400);
    }

    async function crearInstancia(continuar) {
        limpiarError();
        avisoContenido.classList.add("oculto");
        const resp = await fetch("/api/instancia", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                originales: inputOriginales.value,
                ruta: inputRuta.value,
                continuar: continuar,
            }),
        });
        const datos = await resp.json();
        if (resp.status === 409 && datos.estado === "con_contenido") {
            avisoContenido.classList.remove("oculto");
            return;
        }
        if (!resp.ok) {
            mostrarError(datos.error || "Error al crear la instancia.");
            return;
        }
        await iniciarMapeo();
    }

    btnCrear.addEventListener("click", () => crearInstancia(false));
    btnContinuar.addEventListener("click", () => crearInstancia(true));
    btnCambiarRuta.addEventListener("click", () => {
        avisoContenido.classList.add("oculto");
        inputRuta.focus();
    });

    btnAbrir.addEventListener("click", async () => {
        limpiarError();
        const resp = await fetch("/api/instancia/abrir", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ ruta: inputRuta.value }),
        });
        const datos = await resp.json();
        if (!resp.ok) {
            mostrarError(datos.error || "No se pudo abrir la instancia.");
            return;
        }
        if (datos.estado === "creada") {
            await iniciarMapeo();
        } else {
            window.location.href = "/revision";
        }
    });
})();
