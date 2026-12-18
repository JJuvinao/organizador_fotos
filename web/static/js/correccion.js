(function () {
    const CLAVE_PUNTOS = "corr_ver_puntos";

    const tabMezclas = document.getElementById("tab-mezclas");
    const tabPares = document.getElementById("tab-pares");
    const vistaMezclas = document.getElementById("vista-mezclas");
    const vistaPares = document.getElementById("vista-pares");
    const conteoMezclas = document.getElementById("conteo-mezclas");
    const conteoPares = document.getElementById("conteo-pares");
    const estadoCorr = document.getElementById("estado-corr");
    const avisoCorr = document.getElementById("aviso-corr");
    const errorCorr = document.getElementById("error-corr");
    const chkPuntos = document.getElementById("chk-puntos");
    const btnDeshacer = document.getElementById("btn-deshacer");
    const textoSeleccion = document.getElementById("texto-seleccion");
    const btnLimpiarSel = document.getElementById("btn-limpiar-sel");
    const btnMover = document.getElementById("btn-mover-por-organizar");
    const confGrupal = document.getElementById("confirmacion-grupal");
    const textoConfGrupal = document.getElementById("texto-confirmacion-grupal");
    const btnCancelarGrupal = document.getElementById("btn-cancelar-grupal");
    const btnConfirmarGrupal = document.getElementById("btn-confirmar-grupal");
    const seccionOrganizar = document.getElementById("seccion-organizar");
    const conteoPendientes = document.getElementById("conteo-pendientes");
    const bloqueSeguras = document.getElementById("bloque-seguras");
    const listaSeguras = document.getElementById("lista-seguras");
    const btnAceptarSeguras = document.getElementById("btn-aceptar-seguras");
    const bloqueAyuda = document.getElementById("bloque-ayuda");
    const listaAyuda = document.getElementById("lista-ayuda");
    const listaCarpetasCorr = document.getElementById("lista-carpetas-corr");
    const filtroCarpetaPares = document.getElementById("filtro-carpeta-pares");
    const textoFiltroPares = document.getElementById("texto-filtro-pares");
    const listaPares = document.getElementById("lista-pares");
    const selectA = document.getElementById("select-carpeta-a");
    const selectB = document.getElementById("select-carpeta-b");
    const btnJuntarManual = document.getElementById("btn-juntar-manual");
    const confJuntar = document.getElementById("confirmacion-juntar");
    const textoConfJuntar = document.getElementById("texto-confirmacion-juntar");
    const btnCancelarJuntar = document.getElementById("btn-cancelar-juntar");
    const btnConfirmarJuntar = document.getElementById("btn-confirmar-juntar");
    const modalFoto = document.getElementById("modal-foto");
    const modalFotoTitulo = document.getElementById("modal-foto-titulo");
    const modalFotoEstado = document.getElementById("modal-foto-estado");
    const modalFotoImg = document.getElementById("modal-foto-img");
    const btnCerrarModalFoto = document.getElementById("btn-cerrar-modal-foto");

    let versionActual = 0;
    let carpetasDatos = [];
    let paresDatos = [];
    let pendientesCount = 0;
    let filtroParesActual = "";
    const seleccion = new Map(); // foto_id -> {foto_id, rostro, rostros_en_foto}
    const segurasMarcadas = new Map(); // foto_id -> carpeta

    try {
        chkPuntos.checked = localStorage.getItem(CLAVE_PUNTOS) === "1";
    } catch (err) {
        chkPuntos.checked = false;
    }

    function urlMiniatura(base) {
        if (!base) {
            return "";
        }
        const sep = base.includes("?") ? "&" : "?";
        return `${base}${sep}puntos=${chkPuntos.checked ? "1" : "0"}`;
    }

    function claseNivel(textoParecido) {
        if (textoParecido === "Muy parecido") {
            return "nivel-alto";
        }
        if (textoParecido === "Parecido") {
            return "nivel-medio";
        }
        if (textoParecido === "Poco parecido") {
            return "nivel-bajo";
        }
        return "";
    }

    function abrirFoto(fotoUrl, titulo) {
        modalFotoTitulo.textContent = titulo || "Foto";
        modalFotoEstado.textContent = "Cargando foto...";
        modalFotoEstado.classList.remove("oculto");
        modalFotoImg.classList.add("oculto");
        modalFotoImg.onload = () => {
            modalFotoEstado.classList.add("oculto");
            modalFotoImg.classList.remove("oculto");
        };
        modalFotoImg.onerror = () => {
            modalFotoEstado.textContent = "No se pudo cargar la foto.";
            modalFotoEstado.classList.remove("oculto");
            modalFotoImg.classList.add("oculto");
        };
        modalFotoImg.src = fotoUrl;
        if (!modalFoto.open && typeof modalFoto.showModal === "function") {
            modalFoto.showModal();
        }
    }

    function cerrarModalFoto() {
        if (modalFoto.open && typeof modalFoto.close === "function") {
            modalFoto.close();
        }
    }

    btnCerrarModalFoto.addEventListener("click", cerrarModalFoto);
    modalFoto.addEventListener("click", (ev) => {
        if (ev.target === modalFoto) {
            cerrarModalFoto();
        }
    });

    chkPuntos.addEventListener("change", () => {
        try {
            localStorage.setItem(CLAVE_PUNTOS, chkPuntos.checked ? "1" : "0");
        } catch (err) {
            // ignorar si localStorage no está disponible
        }
        const imgs = document.querySelectorAll("img[data-miniatura]");
        for (const img of imgs) {
            img.src = urlMiniatura(img.dataset.miniatura);
        }
    });

    function crearImgMiniatura(base, alt) {
        const img = document.createElement("img");
        img.loading = "lazy";
        img.dataset.miniatura = base || "";
        img.src = urlMiniatura(base);
        img.alt = alt;
        return img;
    }

    function hacerTarjetaClicable(card, chk, inicialmenteMarcada, alAlternar) {
        card.tabIndex = 0;
        card.setAttribute("role", "checkbox");
        chk.tabIndex = -1;

        function aplicarEstado(marcada) {
            chk.checked = marcada;
            card.setAttribute("aria-checked", marcada ? "true" : "false");
            card.classList.toggle("seleccionada", marcada);
        }

        aplicarEstado(inicialmenteMarcada);

        function alternar() {
            const nuevo = !chk.checked;
            aplicarEstado(nuevo);
            alAlternar(nuevo);
        }

        card.addEventListener("click", alternar);
        card.addEventListener("keydown", (ev) => {
            if (ev.key === " " || ev.key === "Enter") {
                ev.preventDefault();
                alternar();
            }
        });
    }

    function mostrarError(texto) {
        errorCorr.textContent = texto;
        errorCorr.classList.remove("oculto");
    }

    function limpiarMensajes() {
        errorCorr.textContent = "";
        errorCorr.classList.add("oculto");
        avisoCorr.textContent = "";
        avisoCorr.classList.add("oculto");
    }

    function mostrarAviso(texto) {
        avisoCorr.textContent = texto;
        avisoCorr.classList.remove("oculto");
    }

    function actualizarBarraSeleccion() {
        const n = seleccion.size;
        textoSeleccion.textContent = `${n} foto(s) seleccionada(s)`;
        btnLimpiarSel.disabled = n === 0;
        btnMover.disabled = n === 0;
    }

    function limpiarHijos(el) {
        while (el.firstChild) {
            el.removeChild(el.firstChild);
        }
    }

    function renderCarpetas() {
        limpiarHijos(listaCarpetasCorr);
        for (const carpeta of carpetasDatos) {
            const details = document.createElement("details");
            details.className = "carpeta-bloque";

            const summary = document.createElement("summary");
            summary.className = "carpeta-titulo";
            summary.textContent = `${carpeta.nombre} (${carpeta.fotos.length} fotos)`;
            details.appendChild(summary);

            const rejilla = document.createElement("div");
            rejilla.className = "rejilla-rostros";
            details.appendChild(rejilla);

            let cargada = false;
            details.addEventListener("toggle", () => {
                if (!details.open || cargada) {
                    return;
                }
                cargada = true;
                for (const foto of carpeta.fotos) {
                    const card = document.createElement("div");
                    card.className = "tarjeta-rostro";

                    const chk = document.createElement("input");
                    chk.type = "checkbox";
                    card.appendChild(chk);

                    hacerTarjetaClicable(card, chk, seleccion.has(foto.foto_id), (marcada) => {
                        if (marcada) {
                            seleccion.set(foto.foto_id, {
                                foto_id: foto.foto_id,
                                rostro: foto.rostro,
                                rostros_en_foto: foto.rostros_en_foto,
                            });
                        } else {
                            seleccion.delete(foto.foto_id);
                        }
                        actualizarBarraSeleccion();
                    });

                    card.appendChild(crearImgMiniatura(foto.miniatura_url, carpeta.nombre));

                    if (foto.parecido) {
                        const span = document.createElement("span");
                        span.className = `etiqueta-parecido ${claseNivel(foto.parecido)}`.trim();
                        span.textContent = foto.parecido;
                        card.appendChild(span);
                    }

                    const ver = document.createElement("button");
                    ver.type = "button";
                    ver.className = "secundario boton-ver";
                    ver.textContent = "ver foto";
                    ver.addEventListener("click", (ev) => {
                        ev.stopPropagation();
                        abrirFoto(foto.foto_url, `${carpeta.nombre} · ${foto.foto_id.slice(0, 8)}`);
                    });
                    card.appendChild(ver);

                    rejilla.appendChild(card);
                }
            });

            listaCarpetasCorr.appendChild(details);
        }
    }

    function renderSelectoresManual() {
        limpiarHijos(selectA);
        limpiarHijos(selectB);
        for (const c of carpetasDatos) {
            for (const sel of [selectA, selectB]) {
                const opt = document.createElement("option");
                opt.value = c.nombre;
                opt.textContent = `${c.nombre} (${c.fotos.length})`;
                sel.appendChild(opt);
            }
        }
        if (carpetasDatos.length > 1) {
            selectB.selectedIndex = 1;
        }
    }

    async function ejecutarPost(url, cuerpo) {
        limpiarMensajes();
        const res = await window.pedirJSON(url, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(cuerpo),
        });
        if (res.status === 409) {
            await recargarTodo();
            mostrarAviso(res.datos.error || "Los datos cambiaron; se recargó la vista.");
            return false;
        }
        if (!res.ok) {
            mostrarError(res.datos.error || "No se pudo completar la operación.");
            return false;
        }
        return true;
    }

    function renderPropuestas(propuestas) {
        pendientesCount = propuestas.length;
        conteoPendientes.textContent = String(pendientesCount);
        segurasMarcadas.clear();
        limpiarHijos(listaSeguras);
        limpiarHijos(listaAyuda);

        if (pendientesCount === 0) {
            seccionOrganizar.classList.add("oculto");
            return;
        }
        seccionOrganizar.classList.remove("oculto");

        const seguras = propuestas.filter((p) => p.segura && p.candidatas.length > 0);
        const ayuda = propuestas.filter((p) => !(p.segura && p.candidatas.length > 0));

        if (seguras.length > 0) {
            bloqueSeguras.classList.remove("oculto");
            for (const p of seguras) {
                const cand = p.candidatas[0];
                segurasMarcadas.set(p.foto_id, cand.carpeta);
                const card = document.createElement("div");
                card.className = "tarjeta-rostro";

                const chk = document.createElement("input");
                chk.type = "checkbox";
                card.appendChild(chk);

                hacerTarjetaClicable(card, chk, true, (marcada) => {
                    if (marcada) {
                        segurasMarcadas.set(p.foto_id, cand.carpeta);
                    } else {
                        segurasMarcadas.delete(p.foto_id);
                    }
                });

                card.appendChild(crearImgMiniatura(p.miniatura_url, cand.carpeta));

                const destTxt = document.createElement("span");
                destTxt.className = `etiqueta-parecido ${claseNivel(cand.parecido)}`.trim();
                destTxt.textContent = `→ ${cand.carpeta} (${cand.parecido || ""})`;
                card.appendChild(destTxt);

                listaSeguras.appendChild(card);
            }
        } else {
            bloqueSeguras.classList.add("oculto");
        }

        if (ayuda.length > 0) {
            bloqueAyuda.classList.remove("oculto");
            for (const p of ayuda) {
                const card = document.createElement("div");
                card.className = "tarjeta-ayuda";

                const cabecera = document.createElement("div");
                cabecera.className = "acciones-inline";
                const img = crearImgMiniatura(p.miniatura_url, "Foto por organizar");
                img.style.width = "72px";
                img.style.height = "72px";
                img.style.objectFit = "cover";
                cabecera.appendChild(img);

                const info = document.createElement("span");
                info.textContent = p.origen ? `Sacada de ${p.origen}` : "Pendiente por organizar";
                cabecera.appendChild(info);
                card.appendChild(cabecera);

                const contCands = document.createElement("div");
                contCands.className = "candidatas-lista";
                for (const c of p.candidatas) {
                    const btn = document.createElement("button");
                    btn.type = "button";
                    btn.className = "btn-candidata";
                    if (c.miniatura_url) {
                        btn.appendChild(crearImgMiniatura(c.miniatura_url, c.carpeta));
                    }
                    const lbl = document.createElement("span");
                    lbl.className = claseNivel(c.parecido);
                    lbl.textContent = `${c.carpeta} (${c.parecido || ""})`;
                    btn.appendChild(lbl);
                    btn.addEventListener("click", async () => {
                        const ok = await ejecutarPost("/api/correccion/reubicar", {
                            version: versionActual,
                            destinos: { [p.foto_id]: c.carpeta },
                        });
                        if (ok) {
                            await recargarTodo();
                        }
                    });
                    contCands.appendChild(btn);
                }

                const btnNueva = document.createElement("button");
                btnNueva.type = "button";
                btnNueva.textContent = "Persona nueva";
                btnNueva.addEventListener("click", async () => {
                    const ok = await ejecutarPost("/api/correccion/reubicar", {
                        version: versionActual,
                        destinos: { [p.foto_id]: null },
                    });
                    if (ok) {
                        await recargarTodo();
                    }
                });
                contCands.appendChild(btnNueva);

                const btnPendiente = document.createElement("button");
                btnPendiente.type = "button";
                btnPendiente.className = "secundario";
                btnPendiente.textContent = "Dejar pendiente";
                btnPendiente.addEventListener("click", () => {
                    card.classList.add("oculto");
                });
                contCands.appendChild(btnPendiente);

                card.appendChild(contCands);
                listaAyuda.appendChild(card);
            }
        } else {
            bloqueAyuda.classList.add("oculto");
        }
    }

    function actualizarFiltroPares() {
        const conteos = new Map();
        for (const par of paresDatos) {
            conteos.set(par.a, (conteos.get(par.a) || 0) + 1);
            conteos.set(par.b, (conteos.get(par.b) || 0) + 1);
        }
        if (filtroParesActual && !conteos.has(filtroParesActual)) {
            filtroParesActual = "";
        }

        limpiarHijos(filtroCarpetaPares);
        const optTodas = document.createElement("option");
        optTodas.value = "";
        optTodas.textContent = "Todas las carpetas";
        filtroCarpetaPares.appendChild(optTodas);

        const nombres = Array.from(conteos.keys()).sort((x, y) =>
            x.localeCompare(y, undefined, { numeric: true })
        );
        for (const nombre of nombres) {
            const opt = document.createElement("option");
            opt.value = nombre;
            opt.textContent = `${nombre} (${conteos.get(nombre)})`;
            filtroCarpetaPares.appendChild(opt);
        }
        filtroCarpetaPares.value = filtroParesActual;
    }

    function renderParesLista() {
        conteoPares.textContent = String(paresDatos.length);
        limpiarHijos(listaPares);

        const filtrados = filtroParesActual
            ? paresDatos.filter((p) => p.a === filtroParesActual || p.b === filtroParesActual)
            : paresDatos;

        textoFiltroPares.textContent = paresDatos.length > 0
            ? `Mostrando ${filtrados.length} de ${paresDatos.length} pares`
            : "";

        if (filtrados.length === 0) {
            const vacio = document.createElement("p");
            vacio.className = "tarjeta";
            vacio.textContent = "No hay pares sugeridos por el momento.";
            listaPares.appendChild(vacio);
            return;
        }

        for (const par of filtrados) {
            const invertir = Boolean(filtroParesActual && par.b === filtroParesActual);
            const nombreIzq = invertir ? par.b : par.a;
            const nombreDer = invertir ? par.a : par.b;
            const muestrasIzq = invertir ? par.muestras_b : par.muestras_a;
            const muestrasDer = invertir ? par.muestras_a : par.muestras_b;

            const card = document.createElement("div");
            card.className = "tarjeta-par";

            const titulo = document.createElement("h3");
            const prefijo = document.createElement("span");
            prefijo.textContent = `${nombreIzq} y ${nombreDer} · `;
            const nivelSpan = document.createElement("span");
            nivelSpan.className = claseNivel(par.parecido);
            nivelSpan.textContent = par.parecido || "";
            titulo.appendChild(prefijo);
            titulo.appendChild(nivelSpan);
            card.appendChild(titulo);

            const grid = document.createElement("div");
            grid.className = "lado-a-lado";

            for (const [nombre, muestras] of [[nombreIzq, muestrasIzq], [nombreDer, muestrasDer]]) {
                const col = document.createElement("div");
                const sub = document.createElement("p");
                sub.textContent = nombre;
                col.appendChild(sub);

                const cont = document.createElement("div");
                cont.className = "muestras-par";
                for (const m of muestras) {
                    cont.appendChild(crearImgMiniatura(m.miniatura_url, nombre));
                }
                col.appendChild(cont);
                grid.appendChild(col);
            }
            card.appendChild(grid);

            const acciones = document.createElement("div");
            acciones.className = "acciones";

            const btnMisma = document.createElement("button");
            btnMisma.type = "button";
            btnMisma.textContent = "Son la misma";
            btnMisma.addEventListener("click", async () => {
                const ok = await ejecutarPost("/api/correccion/juntar", {
                    version: versionActual,
                    a: par.a,
                    b: par.b,
                });
                if (ok) {
                    await recargarTodo();
                }
            });

            const btnDistintas = document.createElement("button");
            btnDistintas.type = "button";
            btnDistintas.className = "secundario";
            btnDistintas.textContent = "Son distintas";
            btnDistintas.addEventListener("click", async () => {
                const ok = await ejecutarPost("/api/correccion/distintas", {
                    version: versionActual,
                    a: par.a,
                    b: par.b,
                });
                if (ok) {
                    await recargarTodo();
                }
            });

            const btnDespues = document.createElement("button");
            btnDespues.type = "button";
            btnDespues.className = "secundario";
            btnDespues.textContent = "Después";
            btnDespues.addEventListener("click", () => {
                card.classList.add("oculto");
            });

            acciones.appendChild(btnMisma);
            acciones.appendChild(btnDistintas);
            acciones.appendChild(btnDespues);
            card.appendChild(acciones);
            listaPares.appendChild(card);
        }
    }

    filtroCarpetaPares.addEventListener("change", () => {
        filtroParesActual = filtroCarpetaPares.value;
        renderParesLista();
    });

    async function recargarTodo() {
        cerrarModalFoto();
        seleccion.clear();
        actualizarBarraSeleccion();

        const resCorr = await window.pedirJSON("/api/correccion");
        if (!resCorr.ok) {
            mostrarError(resCorr.datos.error || "No se pudo cargar la revisión.");
            return;
        }
        versionActual = resCorr.datos.version;
        carpetasDatos = resCorr.datos.carpetas || [];
        btnDeshacer.disabled = !resCorr.datos.puede_deshacer;
        conteoMezclas.textContent = String(carpetasDatos.length);
        estadoCorr.textContent = `${carpetasDatos.length} carpeta(s) · Versión ${versionActual}`;

        renderCarpetas();
        renderSelectoresManual();

        const resProp = await window.pedirJSON("/api/correccion/propuestas");
        if (resProp.ok) {
            renderPropuestas(resProp.datos.propuestas || []);
        }

        const resPares = await window.pedirJSON("/api/correccion/pares");
        if (resPares.ok) {
            paresDatos = resPares.datos.pares || [];
            actualizarFiltroPares();
            renderParesLista();
        }
    }

    tabMezclas.addEventListener("click", () => {
        tabMezclas.classList.add("activa");
        tabPares.classList.remove("activa");
        vistaMezclas.classList.remove("oculto");
        vistaPares.classList.add("oculto");
        limpiarMensajes();
    });

    tabPares.addEventListener("click", () => {
        tabPares.classList.add("activa");
        tabMezclas.classList.remove("activa");
        vistaPares.classList.remove("oculto");
        vistaMezclas.classList.add("oculto");
        limpiarMensajes();
        if (pendientesCount > 0 || seleccion.size > 0) {
            mostrarAviso("Te conviene resolver primero las mezclas");
        }
    });

    btnLimpiarSel.addEventListener("click", () => {
        seleccion.clear();
        actualizarBarraSeleccion();
        renderCarpetas();
    });

    async function enviarSacar() {
        const items = Array.from(seleccion.values()).map((x) => ({
            foto_id: x.foto_id,
            rostro: x.rostro,
        }));
        const ok = await ejecutarPost("/api/correccion/sacar", {
            version: versionActual,
            seleccion: items,
        });
        if (ok) {
            confGrupal.classList.add("oculto");
            await recargarTodo();
        }
    }

    btnMover.addEventListener("click", async () => {
        const grupales = Array.from(seleccion.values()).filter((x) => x.rostros_en_foto > 1);
        if (grupales.length > 0) {
            const maxN = Math.max(...grupales.map((x) => x.rostros_en_foto));
            textoConfGrupal.textContent =
                `En esta foto salen ${maxN} personas, se moverá entera a por_organizar.`;
            confGrupal.classList.remove("oculto");
            return;
        }
        await enviarSacar();
    });

    btnCancelarGrupal.addEventListener("click", () => {
        confGrupal.classList.add("oculto");
    });
    btnConfirmarGrupal.addEventListener("click", enviarSacar);

    btnAceptarSeguras.addEventListener("click", async () => {
        if (segurasMarcadas.size === 0) {
            return;
        }
        const destinos = Object.fromEntries(segurasMarcadas.entries());
        const ok = await ejecutarPost("/api/correccion/reubicar", {
            version: versionActual,
            destinos: destinos,
        });
        if (ok) {
            await recargarTodo();
        }
    });

    btnDeshacer.addEventListener("click", async () => {
        const ok = await ejecutarPost("/api/correccion/deshacer", {
            version: versionActual,
        });
        if (ok) {
            await recargarTodo();
        }
    });

    btnJuntarManual.addEventListener("click", () => {
        const a = selectA.value;
        const b = selectB.value;
        if (!a || !b || a === b) {
            mostrarError("Elige dos carpetas distintas para juntar.");
            return;
        }
        textoConfJuntar.textContent = `¿Juntar ${a} y ${b} en una sola carpeta?`;
        confJuntar.classList.remove("oculto");
    });

    btnCancelarJuntar.addEventListener("click", () => {
        confJuntar.classList.add("oculto");
    });

    btnConfirmarJuntar.addEventListener("click", async () => {
        confJuntar.classList.add("oculto");
        const ok = await ejecutarPost("/api/correccion/juntar", {
            version: versionActual,
            a: selectA.value,
            b: selectB.value,
        });
        if (ok) {
            await recargarTodo();
        }
    });

    recargarTodo();
})();
