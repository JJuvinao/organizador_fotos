(function () {
    const MOTIVOS = {
        muy_pequeno: "Rostro muy pequeño",
        borroso: "Borroso",
        oscuro: "Muy oscuro",
        sobreexpuesto: "Sobreexpuesto",
        sin_puntos: "Sin puntos faciales",
        sin_huella: "Sin huella facial",
    };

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
        const resp = await fetch("/api/revision");
        const datos = await resp.json();
        if (!resp.ok) {
            const err = document.getElementById("mensaje-error");
            err.textContent = datos.error || "No se pudo cargar la revisión.";
            err.classList.remove("oculto");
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
            const resp = await fetch("/api/comparacion/iniciar", { method: "POST" });
            if (resp.ok) {
                window.location.href = "/final";
            }
        });

    cargarRevision();
})();
