// ==============================================================================
// SMART CITIES IOT DASHBOARD - JS CONTROLLER
// Handles progress diagnostics, API queries, and light-blue theme rendering
// ==============================================================================

document.addEventListener('DOMContentLoaded', () => {
    // Referencias a elementos comunes
    const stepConn = document.getElementById('status-conn');
    const stepModels = document.getElementById('status-models');
    const stepControllers = document.getElementById('status-controllers');
    const diagnosticArea = document.getElementById('diagnostic-area');
    
    // Referencias de la página principal (Index)
    const deviceGrid = document.getElementById('device-grid');
    const filterForm = document.getElementById('filter-form');
    
    // Referencias de la página de detalles (Detail)
    const detailContainer = document.getElementById('detail-container');

    // 1. Ejecutar el diagnóstico de progreso
    runDiagnostics();

    function runDiagnostics() {
        fetch('/api/status')
            .then(res => res.json())
            .then(status => {
                updateSidebarTracker(status);
                handleProgressFlow(status);
            })
            .catch(err => {
                console.error("Error al consultar el estado de diagnóstico:", err);
                renderConnectionCrashAlert(err.message);
            });
    }

    // Actualiza visualmente el widget lateral de progreso
    function updateSidebarTracker(status) {
        // --- 1. Conexión a MongoDB ---
        if (status.connection.ok) {
            setStepState(stepConn, 'success', '✓ Conexión OK');
        } else {
            setStepState(stepConn, 'error', '✗ Conexión fallida');
        }

        // --- 2. Definición del Modelo ---
        if (status.connection.ok) {
            if (status.models.ok) {
                setStepState(stepModels, 'success', '✓ Modelos OK');
            } else {
                setStepState(stepModels, 'error', '✗ Modelos incompletos');
            }
        } else {
            setStepState(stepModels, 'pending', '• Modelos pendientes');
        }

        // --- 3. Lógica del Controlador ---
        if (status.connection.ok && status.models.ok) {
            if (status.controllers.ok) {
                setStepState(stepControllers, 'success', '✓ Controladores OK');
            } else {
                setStepState(stepControllers, 'error', '✗ Controladores incompletos');
            }
        } else {
            setStepState(stepControllers, 'pending', '• Controladores pendientes');
        }
    }

    function setStepState(element, state, text) {
        if (!element) return;
        element.className = `step-item ${state}`;
        const span = element.querySelector('.step-text');
        if (span) span.textContent = text;
        
        const icon = element.querySelector('.step-icon');
        if (icon) {
            if (state === 'success') icon.textContent = '✓';
            else if (state === 'error') icon.textContent = '✗';
            else if (state === 'active') icon.textContent = '▶';
            else icon.textContent = '•';
        }
    }

    // Gestiona el flujo del examen de forma incremental
    function handleProgressFlow(status) {
        if (!diagnosticArea) return;

        // Limpiamos el área de diagnósticos
        diagnosticArea.innerHTML = '';

        // Paso 1: Falla de conexión a MongoDB
        if (!status.connection.ok) {
            renderDiagnosticStep1(status.connection.error);
            disableAppInteractivity("Se requiere corregir la conexión a MongoDB para continuar.");
            return;
        }

        // Paso 2: Modelo incompleto
        if (!status.models.ok) {
            renderDiagnosticStep2(status.models.missing_fields, status.models.incorrect_types);
            disableAppInteractivity("Completa el esquema de DeviceStation en models.py.");
            return;
        }

        // Paso 3: Controladores incompletos (NotImplementedError)
        if (!status.controllers.ok) {
            renderDiagnosticStep3(status.controllers.details);
            disableAppInteractivity("Implementa la lógica del controlador en deviceController.py.");
            return;
        }

        // Paso 4: Todo resuelto con éxito
        renderDiagnosticStep4();
        enableAppInteractivity();
    }

    // Renderiza alerta si el servidor Flask se cae o no responde en absoluto
    function renderConnectionCrashAlert(message) {
        if (diagnosticArea) {
            diagnosticArea.innerHTML = `
                <div class="step-diagnostic step-1">
                    <div class="diagnostic-header">❌ Servidor Flask inaccesible</div>
                    <div class="diagnostic-body">
                        No se ha podido obtener el estado del servidor. Asegúrate de haber ejecutado 
                        <code>python run.py</code> y de que no existan errores de sintaxis graves en tus archivos.
                        <p style="margin-top:0.5rem">Detalle del error: <i>${message}</i></p>
                    </div>
                </div>
            `;
        }
        disableAppInteractivity("El servidor de Flask está apagado o tiene errores graves.");
    }

    // Renderiza el diagnóstico del Paso 1 (Conexión)
    function renderDiagnosticStep1(error) {
        diagnosticArea.innerHTML = `
            <div class="step-diagnostic step-1">
                <div class="diagnostic-header">🔴 Paso 1: Conexión Fallida con MongoDB</div>
                <div class="diagnostic-body">
                    La aplicación Flask no ha podido comunicarse con MongoDB local. 
                    <br><strong>Motivo:</strong> El puerto configurado o el servicio están fallando.
                    <br><br>
                    <strong>Instrucciones:</strong>
                    <ul>
                        <li>Inspecciona el método <code>connect()</code> en <code>flaskr/models.py</code>. ¿Es correcto el puerto configurado? (El estándar es 27017).</li>
                        <li>Asegúrate de haber iniciado el servicio de MongoDB en local.</li>
                        <li>Intenta ejecutar <code>python seed.py</code> para comprobar el semillado.</li>
                    </ul>
                    <p style="margin-top:0.75rem; font-size:0.85rem;">Detalle técnico del error: <i>${error}</i></p>
                </div>
            </div>
        `;
    }

    // Renderiza el diagnóstico del Paso 2 (Modelos)
    function renderDiagnosticStep2(missing, incorrect) {
        let detailsHtml = '';
        if (missing.length > 0) {
            detailsHtml += `<li><strong>Atributos omitidos en la clase:</strong> <code>${missing.join(', ')}</code></li>`;
        }
        if (incorrect.length > 0) {
            detailsHtml += `<li><strong>Atributos con tipo incorrecto (ej. DictField usado o GeoPoint incorrecto):</strong> <code>${incorrect.join(', ')}</code></li>`;
        }

        diagnosticArea.innerHTML = `
            <div class="step-diagnostic step-2">
                <div class="diagnostic-header">🟡 Paso 2: Esquema de Modelos Incompleto</div>
                <div class="diagnostic-body">
                    ¡Conexión establecida con éxito! Sin embargo, la clase <code>DeviceStation</code> en <code>flaskr/models.py</code> no está completamente definida.
                    <br><br>
                    <strong>Problemas detectados:</strong>
                    <ul>
                        ${detailsHtml}
                    </ul>
                    <br>
                    <strong>Instrucciones:</strong>
                    <ul>
                        <li>Declara los campos indicados usando los tipos específicos de MongoEngine.</li>
                        <li>Evita el uso de <code>DictField</code> genéricos. Crea documentos embebidos (<code>EmbeddedDocument</code>) para <code>hardware</code> y <code>metrics_summary</code>.</li>
                        <li>Recuerda que <code>coordinates</code> debe usar de forma estricta <code>GeoPointField</code>.</li>
                    </ul>
                </div>
            </div>
        `;
    }

    // Renderiza el diagnóstico del Paso 3 (Controladores)
    function renderDiagnosticStep3(details) {
        const notImpl = [];
        if (details.read_all === 'not_implemented') notImpl.push('read_all_stations()');
        if (details.get_by_id === 'not_implemented') notImpl.push('get_station_by_id()');
        if (details.filter === 'not_implemented') notImpl.push('filter_stations_by_maintenance_and_sensors()');

        diagnosticArea.innerHTML = `
            <div class="step-diagnostic step-3">
                <div class="diagnostic-header">🔵 Paso 3: Controladores no Implementados</div>
                <div class="diagnostic-body">
                    ¡Conexión y Modelos configurados correctamente! Ahora debes programar la lógica del controlador en <code>flaskr/deviceController.py</code>.
                    <br><br>
                    <strong>Funciones pendientes de implementar:</strong>
                    <ul>
                        ${notImpl.map(fn => `<li><code>${fn}</code> (lanza <code>NotImplementedError</code>)</li>`).join('')}
                    </ul>
                    <br>
                    <strong>Instrucciones:</strong>
                    <ul>
                        <li>Abre <code>flaskr/deviceController.py</code> y completa la lógica de consultas de MongoEngine solicitada.</li>
                        <li>Sustituye la línea <code>raise NotImplementedError(...)</code> por la respuesta JSON correspondiente.</li>
                    </ul>
                </div>
            </div>
        `;
    }

    // Todo resuelto
    function renderDiagnosticStep4() {
        diagnosticArea.innerHTML = `
            <div class="step-diagnostic" style="background: var(--color-success-bg); border: 1px solid rgba(16, 185, 129, 0.2); color: var(--color-success-text);">
                <div class="diagnostic-header" style="color: var(--color-success-text)">🟢 ¡Entorno Resuelto con Éxito!</div>
                <div class="diagnostic-body">
                    Todos los pasos de autoevaluación local se han completado. La base de datos está enlazada, los modelos están definidos de forma tipada y los controladores retornan datos correctamente. Puedes probar la aplicación de forma interactiva.
                </div>
            </div>
        `;
    }

    // Deshabilita la interacción con la aplicación si faltan pasos previos
    function disableAppInteractivity(placeholderText) {
        if (deviceGrid) {
            deviceGrid.innerHTML = `
                <div class="empty-state">
                    <h3>🔒 Sección Bloqueada</h3>
                    <p>${placeholderText}</p>
                </div>
            `;
        }
        if (detailContainer) {
            detailContainer.innerHTML = `
                <div class="section-card" style="text-align: center;">
                    <h3>🔒 Vista Detallada Bloqueada</h3>
                    <p>${placeholderText}</p>
                </div>
            `;
        }
        if (filterForm) {
            // Desactivar campos del formulario
            const inputs = filterForm.querySelectorAll('input, button');
            inputs.forEach(el => el.disabled = true);
        }
    }

    // Habilita la interactividad y realiza la carga de datos
    function enableAppInteractivity() {
        if (filterForm) {
            const inputs = filterForm.querySelectorAll('input, button');
            inputs.forEach(el => el.disabled = false);
        }

        // Si estamos en la página principal, cargamos los dispositivos
        if (deviceGrid) {
            fetchDevices('/api/devices');
            
            // Adjuntamos manejador al filterForm (evitando duplicar si ya tiene)
            if (filterForm && !filterForm.dataset.listenerAttached) {
                filterForm.dataset.listenerAttached = "true";
                filterForm.addEventListener('submit', (e) => {
                    e.preventDefault();
                    const sensor = document.getElementById('sensor-filter').value.trim();
                    const minCost = document.getElementById('min-cost-filter').value.trim();
                    
                    let endpoint = '/api/devices/filter';
                    const params = [];
                    if (sensor) params.push(`sensor=${encodeURIComponent(sensor)}`);
                    if (minCost) params.push(`min_cost=${encodeURIComponent(minCost)}`);
                    
                    if (params.length > 0) {
                        endpoint += '?' + params.join('&');
                    } else {
                        endpoint = '/api/devices';
                    }
                    
                    fetchDevices(endpoint);
                });

                filterForm.addEventListener('reset', () => {
                    setTimeout(() => {
                        fetchDevices('/api/devices');
                    }, 50);
                });
            }
        }

        // Si estamos en la página de detalles, cargamos el detalle
        if (detailContainer) {
            const deviceId = detailContainer.dataset.deviceId;
            if (deviceId) {
                fetchDeviceDetail(deviceId);
            }
        }
    }

    // ==========================================================================
    // CARGA DE DATOS: LISTADO
    // ==========================================================================
    function fetchDevices(url) {
        deviceGrid.innerHTML = '<div class="empty-state"><p>Cargando dispositivos de monitorización...</p></div>';

        fetch(url)
            .then(response => {
                if (!response.ok) {
                    throw new Error(`Error en API (HTTP ${response.status})`);
                }
                return response.json();
            })
            .then(devices => {
                renderDeviceList(devices);
            })
            .catch(error => {
                console.error("Error fetching devices:", error);
                deviceGrid.innerHTML = `
                    <div class="empty-state">
                        <h3 style="color: var(--color-error)">⚠️ Error en consulta</h3>
                        <p>No se pudo consultar el controlador: <i>${error.message}</i></p>
                    </div>
                `;
            });
    }

    function renderDeviceList(devices) {
        deviceGrid.innerHTML = '';

        if (!devices || devices.length === 0) {
            deviceGrid.innerHTML = `
                <div class="empty-state">
                    <h3>🔍 Sin resultados</h3>
                    <p>No se encontraron estaciones IoT activas que coincidan con la búsqueda.</p>
                </div>
            `;
            return;
        }

        devices.forEach(device => {
            const sensorsHtml = (device.hardware && device.hardware.sensors) 
                ? device.hardware.sensors.map(s => `<span class="sensor-tag">${s}</span>`).join('') 
                : '<span class="text-muted">Ninguno</span>';

            const totalReadings = (device.metrics_summary && device.metrics_summary.total_readings !== undefined) 
                ? device.metrics_summary.total_readings.toLocaleString() 
                : 'N/A';

            const card = document.createElement('div');
            card.className = 'device-card';
            card.innerHTML = `
                <div class="card-header">
                    <span class="device-id">${device.device_id || 'N/A'}</span>
                    <span class="status-badge ${device.status || 'inactive'}">${device.status || 'inactive'}</span>
                </div>
                <h3 class="location-title">${device.location_name || 'Estación sin nombre'}</h3>
                <div class="card-body">
                    <p style="font-size: 0.8rem; color: var(--text-secondary); margin-bottom:0.25rem;">Sensores instalados:</p>
                    <div class="sensors-list">
                        ${sensorsHtml}
                    </div>
                </div>
                <div class="card-footer">
                    <div class="readings-count">Lecturas: <span>${totalReadings}</span></div>
                    <a href="/device/${device.device_id}" class="detail-link">Detalles &rarr;</a>
                </div>
            `;
            deviceGrid.appendChild(card);
        });
    }

    // ==========================================================================
    // CARGA DE DATOS: DETALLE
    // ==========================================================================
    function fetchDeviceDetail(id) {
        fetch(`/api/devices/${id}`)
            .then(response => {
                if (response.status === 404) {
                    throw new Error("Dispositivo no encontrado (404)");
                }
                if (!response.ok) {
                    throw new Error(`Error en API (HTTP ${response.status})`);
                }
                return response.json();
            })
            .then(device => {
                renderDeviceDetail(device);
            })
            .catch(error => {
                console.error("Error fetching device detail:", error);
                detailContainer.innerHTML = `
                    <div class="section-card" style="text-align: center; border-color: var(--color-error)">
                        <h3 style="color: var(--color-error); margin-bottom: 1rem">⚠️ Error al cargar el dispositivo</h3>
                        <p>${error.message}</p>
                        <p style="margin-top: 1rem"><a href="/" class="btn btn-secondary">Volver al panel</a></p>
                    </div>
                `;
            });
    }

    function renderDeviceDetail(device) {
        const totalReadings = (device.metrics_summary && device.metrics_summary.total_readings !== undefined) 
            ? device.metrics_summary.total_readings.toLocaleString() 
            : 'N/A';
        const alertsTriggered = (device.metrics_summary && device.metrics_summary.alerts_triggered !== undefined) 
            ? device.metrics_summary.alerts_triggered 
            : 'N/A';
        
        let coordsHtml = 'N/A';
        if (device.coordinates && Array.isArray(device.coordinates) && device.coordinates.length === 2) {
            coordsHtml = `${device.coordinates[0]}, ${device.coordinates[1]}`;
        }

        let logsHtml = '<tr><td colspan="4" class="text-muted" style="text-align: center">No hay registros de mantenimiento</td></tr>';
        if (device.maintenance_logs && Array.isArray(device.maintenance_logs) && device.maintenance_logs.length > 0) {
            logsHtml = device.maintenance_logs.map(log => `
                <tr>
                    <td><strong>${log.technician || 'N/A'}</strong></td>
                    <td>${log.date || 'N/A'}</td>
                    <td>${log.action || 'N/A'}</td>
                    <td class="cost-highlight">$${(log.cost || 0).toFixed(2)}</td>
                </tr>
            `).join('');
        }

        const sensorsHtml = (device.hardware && device.hardware.sensors) 
            ? device.hardware.sensors.map(s => `<span class="sensor-tag">${s}</span>`).join('') 
            : '<span class="text-muted">Ninguno</span>';

        detailContainer.innerHTML = `
            <div class="header-content" style="margin-bottom: 2rem; border-bottom: 1px solid var(--border-color); padding-bottom: 1.5rem">
                <div>
                    <span class="device-id" style="font-size: 0.9rem">${device.device_id || 'N/A'}</span>
                    <h2 style="font-size: 2rem; font-weight: 800; margin-top: 0.5rem; color: var(--color-primary)">${device.location_name || 'Estación IoT'}</h2>
                </div>
                <span class="status-badge ${device.status || 'inactive'}" style="font-size: 0.9rem; padding: 0.5rem 1rem">${device.status || 'inactive'}</span>
            </div>
            
            <div class="detail-layout">
                <div class="detail-main">
                    <div class="section-card">
                        <h3 class="section-title">🛠️ Historial de Mantenimiento</h3>
                        <div style="overflow-x: auto">
                            <table>
                                <thead>
                                    <tr>
                                        <th>Técnico</th>
                                        <th>Fecha</th>
                                        <th>Acción Realizada</th>
                                        <th>Coste</th>
                                    </tr>
                                </thead>
                                <tbody>
                                    ${logsHtml}
                                </tbody>
                            </table>
                        </div>
                    </div>
                </div>
                
                <div class="detail-sidebar">
                    <div class="section-card">
                        <h3 class="section-title">📐 Hardware & Ubicación</h3>
                        
                        <div class="detail-info-row">
                            <span class="detail-info-label">Versión Firmware</span>
                            <span class="detail-info-value">${(device.hardware && device.hardware.firmware_version) || 'N/A'}</span>
                        </div>
                        <div class="detail-info-row">
                            <span class="detail-info-label">Coordenadas (Lat, Lon)</span>
                            <span class="detail-info-value">${coordsHtml}</span>
                        </div>
                        <div class="detail-info-row" style="flex-direction: column; gap: 0.5rem; align-items: flex-start">
                            <span class="detail-info-label">Sensores Instalados</span>
                            <div class="sensors-list" style="margin-top: 0.25rem">
                                ${sensorsHtml}
                            </div>
                        </div>
                    </div>
                    
                    <div class="section-card">
                        <h3 class="section-title">📊 Resumen de Métricas</h3>
                        
                        <div class="detail-info-row">
                            <span class="detail-info-label">Lecturas Totales</span>
                            <span class="detail-info-value" style="color: var(--color-accent)">${totalReadings}</span>
                        </div>
                        <div class="detail-info-row">
                            <span class="detail-info-label">Alertas Disparadas</span>
                            <span class="detail-info-value" style="color: ${alertsTriggered > 0 ? 'var(--color-error)' : 'var(--text-main)'}">${alertsTriggered}</span>
                        </div>
                    </div>
                </div>
            </div>
        `;
    }
});
