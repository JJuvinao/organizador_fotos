(function () {
    const resumenSalida = document.getElementById("resumen-salida");
    const listaCarpetas = document.getElementById("lista-carpetas");
    const espacioDatos = document.getElementById("espacio-datos");
    const btnPedirTerminar = document.getElementById("btn-pedir-terminar");
    const confirmacion = document.getElementById("confirmacion-terminar");
    const textoConfirmacion = document.getElementById("texto-confirmacion");
    const btnCancelar = document.getElementById("btn-cancelar-terminar");
    const btnConfirmar = document.getElementById("btn-confirmar-terminar");
    const mensajeFinal = document.getElementById("mensaje-final");
    const btnNuevaInstancia = document.getElementById("btn-nueva-instancia");
    const mensajeError = document.getElementById("mensaje-error");

    let bytesALiberar = 0;
    let rutaFotos = "";

    function formatearTamano(bytes) {
        if (bytes < 1024) {
            return `${bytes} B`;
        }
        if (bytes < 1024 * 1024) {
            return `${(bytes / 1024).toFixed(1)} KB`;
        }
        return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
    }

    function mostrarInforme(informe) {
        resumenSalida.textContent = `Fotos de entrada: ${informe.total_entrada} | Fotos copiadas: ${informe.total_salida}`;
        while (listaCarpetas.firstChild) {
            listaCarpetas.removeChild(listaCarpetas.firstChild);
        }
        for (const [carpeta, cantidad] of Object.entries(informe.por_carpeta || {})) {
            const li = document.createElement("li");
            li.textContent = `${carpeta}: ${cantidad} foto(s)`;
            listaCarpetas.appendChild(li);
        }
    }

    async function cargarFinal() {
        let resp = await fetch("/api/final");
        let datos = await resp.json();
        if (!resp.ok) {
            mensajeError.textContent = datos.error || "No se pudo cargar el estado final.";
            mensajeError.classList.remove("oculto");
            return;
        }

        if (!datos.informe && datos.estado === "comparada") {
            const salidaResp = await fetch("/api/salida", { method: "POST" });
            const salidaDatos = await salidaResp.json();
            if (!salidaResp.ok) {
                mensajeError.textContent = salidaDatos.error || "Error al copiar las fotos.";
                mensajeError.classList.remove("oculto");
                return;
            }
            mostrarInforme(salidaDatos);
            resp = await fetch("/api/final");
            datos = await resp.json();
        } else if (datos.informe) {
            mostrarInforme(datos.informe);
        }

        bytesALiberar = datos.espacio_datos_bytes || 0;
        rutaFotos = datos.ruta_fotos || "";
        espacioDatos.textContent = `Archivos temporales en _datos/: ${formatearTamano(bytesALiberar)}`;

        if (datos.estado === "terminada") {
            btnPedirTerminar.disabled = true;
            mensajeFinal.textContent = `Instancia terminada. Los archivos temporales fueron eliminados. Tus fotos organizadas están en ${rutaFotos}.`;
            mensajeFinal.classList.remove("oculto");
            btnNuevaInstancia.classList.remove("oculto");
        }
    }

    btnPedirTerminar.addEventListener("click", () => {
        textoConfirmacion.textContent =
            `Se borrará únicamente la carpeta _datos/ y se liberarán ${formatearTamano(bytesALiberar)}. Las fotos organizadas y originales no se tocarán.`;
        confirmacion.classList.remove("oculto");
    });

    btnCancelar.addEventListener("click", () => {
        confirmacion.classList.add("oculto");
    });

    btnConfirmar.addEventListener("click", async () => {
        const resp = await fetch("/api/terminar", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ confirmado: true }),
        });
        const datos = await resp.json();
        if (!resp.ok) {
            mensajeError.textContent = datos.error || "No se pudo terminar la instancia.";
            mensajeError.classList.remove("oculto");
            return;
        }
        confirmacion.classList.add("oculto");
        btnPedirTerminar.disabled = true;
        mensajeFinal.textContent = `Instancia terminada. Los archivos temporales fueron eliminados. Tus fotos organizadas están en ${rutaFotos}.`;
        mensajeFinal.classList.remove("oculto");
        btnNuevaInstancia.classList.remove("oculto");
    });

    cargarFinal();
})();
