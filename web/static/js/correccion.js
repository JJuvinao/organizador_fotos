(function () {
    const tabMezclas = document.getElementById("tab-mezclas");
    const tabPares = document.getElementById("tab-pares");
    const vistaMezclas = document.getElementById("vista-mezclas");
    const vistaPares = document.getElementById("vista-pares");
    const conteoMezclas = document.getElementById("conteo-mezclas");
    const conteoPares = document.getElementById("conteo-pares");
    const estadoCorr = document.getElementById("estado-corr");
    const avisoCorr = document.getElementById("aviso-corr");
    const errorCorr = document.getElementById("error-corr");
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
    const listaPares = document.getElementById("lista-pares");
    const selectA = document.getElementById("select-carpeta-a");
    const selectB = document.getElementById("select-carpeta-b");
    const btnJuntarManual = document.getElementById("btn-juntar-manual");
    const confJuntar = document.getElementById("confirmacion-juntar");
    const textoConfJuntar = document.getElementById("texto-confirmacion-juntar");
    const btnCancelarJuntar = document.getElementById("btn-cancelar-juntar");
    const btnConfirmarJuntar = document.getElementById("btn-confirmar-juntar");

    let versionActual = 0;
    let carpetasDatos = [];
    let pendientesCount = 0;
    const seleccion = new Map(); // foto_id -> {foto_id, rostro, rostros_en_foto}
    const segurasMarcadas = new Map(); // foto_id -> carpeta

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
                    card.className = seleccion.has(foto.foto_id)
                        ? "tarjeta-rostro seleccionada"
                        : "tarjeta-rostro";

                    const chk = document.createElement("input");
                    chk.type = "checkbox";
                    chk.checked = seleccion.has(foto.foto_id);
                    chk.addEventListener("change", () => {
                        if (chk.checked) {
                            seleccion.set(foto.foto_id, {
                                foto_id: foto.foto_id,
                                rostro: foto.rostro,
                                rostros_en_foto: foto.rostros_en_foto,
                            });
                            card.classList.add("seleccionada");
                        } else {
                            seleccion.delete(foto.foto_id);
                            card.classList.remove("seleccionada");
                        }
                        actualizarBarraSeleccion();
                    });
                    card.appendChild(chk);

                    const img = document.createElement("img");
                    img.loading = "lazy";
                    img.src = foto.miniatura_url;
                    img.alt = carpeta.nombre;
                    card.appendChild(img);

                    if (foto.parecido) {
                        const span = document.createElement("span");
                        span.className = "etiqueta-parecido";
                        span.textContent = foto.parecido;
                        card.appendChild(span);
                    }

                    const ver = document.createElement("a");
                    ver.className = "enlace-ver";
                    ver.href = foto.foto_url;
                    ver.target = "_blank";
                    ver.rel = "noopener";
                    ver.textContent = "ver foto";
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
                card.className = "tarjeta-rostro seleccionada";

                const chk = document.createElement("input");
                chk.type = "checkbox";
                chk.checked = true;
                chk.addEventListener("change", () => {
                    if (chk.checked) {
                        segurasMarcadas.set(p.foto_id, cand.carpeta);
                        card.classList.add("seleccionada");
                    } else {
                        segurasMarcadas.delete(p.foto_id);
                        card.classList.remove("seleccionada");
                    }
                });
                card.appendChild(chk);

                const img = document.createElement("img");
                img.loading = "lazy";
                img.src = p.miniatura_url;
                img.alt = cand.carpeta;
                card.appendChild(img);

                const destTxt = document.createElement("span");
                destTxt.className = "etiqueta-parecido";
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
                const img = document.createElement("img");
                img.loading = "lazy";
                img.src = p.miniatura_url;
                img.alt = "Foto por organizar";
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
                        const cimg = document.createElement("img");
                        cimg.loading = "lazy";
                        cimg.src = c.miniatura_url;
                        cimg.alt = c.carpeta;
                        btn.appendChild(cimg);
                    }
                    const lbl = document.createElement("span");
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

    function renderPares(pares) {
        conteoPares.textContent = String(pares.length);
        limpiarHijos(listaPares);

        if (pares.length === 0) {
            const vacio = document.createElement("p");
            vacio.className = "tarjeta";
            vacio.textContent = "No hay pares sugeridos por el momento.";
            listaPares.appendChild(vacio);
            return;
        }

        for (const par of pares) {
            const card = document.createElement("div");
            card.className = "tarjeta-par";

            const titulo = document.createElement("h3");
            titulo.textContent = `${par.a} y ${par.b} · ${par.parecido || ""}`;
            card.appendChild(titulo);

            const grid = document.createElement("div");
            grid.className = "lado-a-lado";

            for (const [nombre, muestras] of [[par.a, par.muestras_a], [par.b, par.muestras_b]]) {
                const col = document.createElement("div");
                const sub = document.createElement("p");
                sub.textContent = nombre;
                col.appendChild(sub);

                const cont = document.createElement("div");
                cont.className = "muestras-par";
                for (const m of muestras) {
                    const img = document.createElement("img");
                    img.loading = "lazy";
                    img.src = m.miniatura_url;
                    img.alt = nombre;
                    cont.appendChild(img);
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

    async function recargarTodo() {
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
            renderPares(resPares.datos.pares || []);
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
