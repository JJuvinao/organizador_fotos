(function () {
    const inputOriginales = document.getElementById("originales");
    const inputRuta = document.getElementById("ruta-instancia");
    const btnElegirOriginales = document.getElementById("btn-elegir-originales");
    const btnElegirInstancia = document.getElementById("btn-elegir-instancia");
    const btnCrear = document.getElementById("btn-crear");
    const btnAbrir = document.getElementById("btn-abrir");
    const avisoContenido = document.getElementById("aviso-contenido");
    const btnCambiarRuta = document.getElementById("btn-cambiar-ruta");
    const btnContinuar = document.getElementById("btn-continuar");
    const panelProgreso = document.getElementById("panel-progreso");
    const barraProgreso = document.getElementById("barra-progreso");
    const textoProgreso = document.getElementById("texto-progreso");
    const mensajeError = document.getElementById("mensaje-error");

    function actualizarBotonCrear() {
        btnCrear.disabled = !(inputOriginales.value.trim() && inputRuta.value.trim());
    }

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
        const { ok, datos } = await window.pedirJSON("/api/mapeo/iniciar", { method: "POST" });
        if (!ok) {
            mostrarError(datos.error || "No se pudo iniciar el mapeo.");
            panelProgreso.classList.add("oculto");
            return;
        }
        const timer = setInterval(async () => {
            const res = await window.pedirJSON("/api/mapeo/estado");
            if (!res.ok) {
                clearInterval(timer);
                mostrarError(res.datos.error || "Error consultando el progreso.");
                return;
            }
            const est = res.datos;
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
        const { ok, status, datos } = await window.pedirJSON("/api/instancia", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                originales: inputOriginales.value,
                ruta: inputRuta.value,
                continuar: continuar,
            }),
        });
        if (status === 409 && datos.estado === "con_contenido") {
            avisoContenido.classList.remove("oculto");
            return;
        }
        if (!ok) {
            mostrarError(datos.error || "Error al crear la instancia.");
            return;
        }
        await iniciarMapeo();
    }

    btnElegirOriginales.addEventListener("click", () => {
        window.abrirSelectorCarpeta(
            "Elegir carpeta de fotos originales",
            inputOriginales.value,
            (ruta) => {
                inputOriginales.value = ruta;
                actualizarBotonCrear();
            }
        );
    });

    btnElegirInstancia.addEventListener("click", () => {
        window.abrirSelectorCarpeta(
            "Elegir carpeta de la instancia",
            inputRuta.value,
            (ruta) => {
                inputRuta.value = ruta;
                actualizarBotonCrear();
            }
        );
    });

    btnCrear.addEventListener("click", () => crearInstancia(false));
    btnContinuar.addEventListener("click", () => crearInstancia(true));
    btnCambiarRuta.addEventListener("click", () => {
        avisoContenido.classList.add("oculto");
        btnElegirInstancia.click();
    });

    btnAbrir.addEventListener("click", () => {
        limpiarError();
        window.abrirSelectorCarpeta(
            "Reabrir instancia existente",
            inputRuta.value,
            async (ruta) => {
                inputRuta.value = ruta;
                actualizarBotonCrear();
                const { ok, datos } = await window.pedirJSON("/api/instancia/abrir", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ ruta: ruta }),
                });
                if (!ok) {
                    mostrarError(datos.error || "No se pudo abrir la instancia.");
                    return;
                }
                if (datos.estado === "creada") {
                    await iniciarMapeo();
                } else if (datos.estado === "organizada" || datos.estado === "terminada") {
                    window.location.href = "/final";
                } else {
                    window.location.href = "/revision";
                }
            }
        );
    });

    actualizarBotonCrear();
})();
