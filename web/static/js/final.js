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
    const btnRevisar = document.getElementById("btn-revisar");
    const mensajeError = document.getElementById("mensaje-error");

    let bytesALiberar = 0;
    let rutaFotos = "";
    let datosPresentes = true;
    let porOrganizar = 0;

    function formatearTamano(bytes) {
        if (bytes < 1024) {
            return `${bytes} B`;
        }
        if (bytes < 1024 * 1024) {
            return `${(bytes / 1024).toFixed(1)} KB`;
        }
        return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
    }

    function mostrarError(texto) {
        mensajeError.textContent = texto;
        mensajeError.classList.remove("oculto");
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
        let res = await window.pedirJSON("/api/final");
        if (!res.ok) {
            mostrarError(res.datos.error || "No se pudo cargar el estado final.");
            return;
        }
        let datos = res.datos;

        if (datos.estado === "comparada") {
            const salida = await window.pedirJSON("/api/salida", { method: "POST" });
            if (!salida.ok) {
                mostrarError(salida.datos.error || "Error al copiar las fotos.");
                return;
            }
            mostrarInforme(salida.datos);
            res = await window.pedirJSON("/api/final");
            if (!res.ok) {
                mostrarError(res.datos.error || "No se pudo actualizar el estado final.");
                return;
            }
            datos = res.datos;
        } else if (datos.informe) {
            mostrarInforme(datos.informe);
        }

        bytesALiberar = datos.espacio_datos_bytes || 0;
        rutaFotos = datos.ruta_fotos || "";
        datosPresentes = Boolean(datos.datos_presentes);
        porOrganizar = datos.por_organizar || 0;

        if (datos.estado === "terminada") {
            espacioDatos.textContent = "Archivos temporales eliminados.";
            btnPedirTerminar.disabled = true;
            if (btnRevisar) {
                btnRevisar.classList.add("oculto");
            }
            mensajeFinal.textContent = `Instancia terminada. Los archivos temporales fueron eliminados. Tus fotos organizadas están en ${rutaFotos}.`;
            mensajeFinal.classList.remove("oculto");
            btnNuevaInstancia.classList.remove("oculto");
        } else if (!datosPresentes) {
            espacioDatos.textContent =
                "Los archivos temporales ya no existen (¿se borraron a mano?). Puedes terminar la instancia igualmente.";
        } else {
            espacioDatos.textContent = `Archivos temporales en _datos/: ${formatearTamano(bytesALiberar)}`;
        }
    }

    btnPedirTerminar.addEventListener("click", () => {
        const base = datosPresentes
            ? `Se borrará únicamente la carpeta _datos/ y se liberarán ${formatearTamano(bytesALiberar)}. Las fotos organizadas y originales no se tocarán.`
            : "Los archivos temporales ya no existen. Se marcará la instancia como terminada sin tocar tus fotos.";
        const extraRevision = "Después de terminar no podrás usar la revisión.";
        const extraPendientes = porOrganizar > 0
            ? `Te quedan ${porOrganizar} fotos en por_organizar.`
            : "";
        textoConfirmacion.textContent = [base, extraRevision, extraPendientes].filter(Boolean).join(" ");
        confirmacion.classList.remove("oculto");
    });

    btnCancelar.addEventListener("click", () => {
        confirmacion.classList.add("oculto");
    });

    btnConfirmar.addEventListener("click", async () => {
        const { ok, datos } = await window.pedirJSON("/api/terminar", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ confirmado: true }),
        });
        if (!ok) {
            mostrarError(datos.error || "No se pudo terminar la instancia.");
            return;
        }
        confirmacion.classList.add("oculto");
        btnPedirTerminar.disabled = true;
        if (btnRevisar) {
            btnRevisar.classList.add("oculto");
        }
        mensajeFinal.textContent = `Instancia terminada. Los archivos temporales fueron eliminados. Tus fotos organizadas están en ${rutaFotos}.`;
        mensajeFinal.classList.remove("oculto");
        btnNuevaInstancia.classList.remove("oculto");
    });

    cargarFinal();
})();
