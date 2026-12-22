-- =====================================================
-- schema-postgres.sql
-- Refleja el estado real de las tablas del proyecto.
-- Edición manual. NO se genera con scripts/sync_schema.py
-- (ese script leía Supabase y sobreescribía este archivo —
-- deprecado, no usar más).
-- El flujo correcto es el inverso: este archivo es la fuente
-- de verdad y se aplica a la base con scripts/aplicar_schema.py.
-- =====================================================
 
-- NOTA: raypac_entries tiene dos columnas parecidas:
-- "numero_correlatico" (con typo, columna original) y
-- "numero_correlativo" (agregada después, bien escrita).
-- No se sabe con certeza si son la misma columna duplicada por
-- error o dos columnas distintas en uso. Verificar contra
-- Supabase (\d raypac_entries) antes de eliminar cualquiera.
 
-- Tipos ENUM
CREATE TYPE estado_botones_enum AS ENUM ('NO APLICA', 'OK', 'ROTO', 'SIN FUNCIONAR', 'HISTORICO');
CREATE TYPE estado_carcaza_enum AS ENUM ('NO APLICA', 'BUENO', 'CON TORNILLOS FALTANTES', 'EXCELENTE', 'MALO', 'OK', 'RAJADA', 'REGULAR', 'ROTA', 'HISTORICO');
CREATE TYPE estado_cubre_feedwheel_enum AS ENUM ('NO APLICA', 'CON TORNILLOS FALTANTES', 'FALTANTE', 'GOLPEADO', 'OK', 'RAJADO', 'ROTO', 'HISTORICO');
CREATE TYPE estado_cuchilla_enum AS ENUM ('NO APLICA', 'CON DIENTES FALTANTES', 'DESGASTADA', 'FALTANTE', 'OK', 'ROTA', 'SIN FILO', 'HISTORICO');
CREATE TYPE estado_equipo_enum AS ENUM ('NO APLICA', 'BUENO', 'EXCELENTE', 'MALO', 'OK', 'REGULAR', 'HISTORICO');
CREATE TYPE estado_mango_enum AS ENUM ('NO APLICA', 'CON TORNILLOS FALTANTES', 'GOLPEADO', 'OK', 'RAJADO', 'ROTO', 'HISTORICO');
CREATE TYPE estado_motor_arrastre_enum AS ENUM ('NO APLICA', 'A PROBAR', 'FUNCIONAMIENTO OK', 'NO FUNCIONA', 'HISTORICO');
CREATE TYPE estado_motor_sellado_enum AS ENUM ('NO APLICA', 'A PROBAR', 'FUNCIONAMIENTO OK', 'NO FUNCIONA', 'HISTORICO');
CREATE TYPE estado_resorte_manija_enum AS ENUM ('NO APLICA', 'DESGASTADO', 'FALTANTE', 'OK', 'ROTO', 'HISTORICO');
CREATE TYPE estado_rueda_arrastre_enum AS ENUM ('NO APLICA', 'DESGASTADO', 'FALTANTE', 'OK', 'HISTORICO');
CREATE TYPE estado_servo_enum AS ENUM ('NO APLICA', 'A PROBAR', 'FALTANTE', 'OK', 'ROTO', 'TRABADO', 'HISTORICO');
 
-- Tablas sin dependencias
CREATE TABLE users (
    id SERIAL PRIMARY KEY,
    email TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    nombre TEXT,
    role TEXT NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);
 
CREATE TABLE clientes (
    id SERIAL PRIMARY KEY,
    nombre TEXT NOT NULL UNIQUE,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);

-- Listas que ADMIN maneja desde Admin → Listas (#400/#411): comerciales, etc.
-- No se borran filas, se desactivan. La semilla la carga migrate_db().
CREATE TABLE opciones (
    id SERIAL PRIMARY KEY,
    lista TEXT NOT NULL,
    valor TEXT NOT NULL,
    extra TEXT,
    activo BOOLEAN NOT NULL DEFAULT TRUE,
    orden INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (lista, valor)
);
 
CREATE TABLE matriz_repuestos (
    id SERIAL PRIMARY KEY,
    numero INTEGER NOT NULL,
    codigo_repuesto TEXT NOT NULL UNIQUE,
    item TEXT NOT NULL,
    cantidad_inicial INTEGER NOT NULL,
    cantidad_actual INTEGER NOT NULL,
    ubicacion TEXT NOT NULL,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);
 
CREATE TABLE raypac_entries (
    id SERIAL PRIMARY KEY,
    fecha_recepcion DATE NOT NULL,
    tipo_solicitud TEXT NOT NULL,
    cliente TEXT NOT NULL,
    numero_serie TEXT NOT NULL,
    modelo_maquina TEXT NOT NULL,
    tipo_maquina TEXT NOT NULL,
    numero_bateria TEXT,
    numero_cargador TEXT,
    diagnostico_ingreso TEXT,
    comercial TEXT NOT NULL,
    mail_comercial TEXT NOT NULL,
    numero_remito TEXT,
    is_frozen BOOLEAN DEFAULT FALSE,
    frozen_at DATE,
    unfrozen_by TEXT,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    contacto_cliente TEXT,
    email_cliente TEXT,
    estado_envio_equipos TEXT DEFAULT 'PENDIENTE',
    fecha_envio_equipos TIMESTAMP,
    numero_correlativo INTEGER
);
 
CREATE TABLE usuarios_notificaciones (
    id SERIAL PRIMARY KEY,
    email VARCHAR(255) NOT NULL UNIQUE,
    nombre VARCHAR(100),
    activo BOOLEAN NOT NULL DEFAULT TRUE,
    fecha_creacion TIMESTAMP NOT NULL DEFAULT NOW()
);

-- Campanita de DML (#170/#258): qué máquina o envío de repuestos llegado de
-- RAYPAC ya vio cada usuario. tipo = 'MAQUINA' (raypac_entries.id) o
-- 'REPUESTO' (envios_repuestos.id). Sin fila = todavía no lo vio.
CREATE TABLE avisos_vistos (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    tipo TEXT NOT NULL,
    ref_id INTEGER NOT NULL,
    visto_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (user_id, tipo, ref_id)
);

-- Depende de matriz_repuestos
CREATE TABLE stock_dml (
    id SERIAL PRIMARY KEY,
    codigo_repuesto TEXT NOT NULL UNIQUE,
    item TEXT,
    cantidad INTEGER NOT NULL DEFAULT 0,
    cantidad_minima INTEGER DEFAULT 2,
    estado_alerta TEXT DEFAULT 'OK',
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (codigo_repuesto) REFERENCES matriz_repuestos (codigo_repuesto)
);
 
CREATE TABLE stock_ubicaciones (
    id SERIAL PRIMARY KEY,
    codigo_repuesto TEXT NOT NULL,
    ubicacion TEXT NOT NULL,
    cantidad INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    codigo_ubicacion_fisica TEXT DEFAULT 'SIN UBICACIÓN',
    UNIQUE (codigo_repuesto, ubicacion),
    FOREIGN KEY (codigo_repuesto) REFERENCES matriz_repuestos (codigo_repuesto)
);
 
CREATE TABLE stock_alertas (
    id SERIAL PRIMARY KEY,
    codigo_repuesto TEXT NOT NULL,
    item TEXT,
    cantidad_actual INTEGER,
    nivel_alerta TEXT NOT NULL,
    email_enviado BOOLEAN DEFAULT FALSE,
    fecha_alerta TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    fecha_resuelto DATE,
    FOREIGN KEY (codigo_repuesto) REFERENCES matriz_repuestos (codigo_repuesto)
);
 
CREATE TABLE estadisticas_repuestos (
    id SERIAL PRIMARY KEY,
    codigo_repuesto TEXT NOT NULL,
    item TEXT,
    cantidad_utilizada INTEGER DEFAULT 0,
    fecha_ultimo_uso DATE,
    total_usos INTEGER DEFAULT 0,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (codigo_repuesto) REFERENCES matriz_repuestos (codigo_repuesto)
);
 
-- Depende de users
CREATE TABLE freezing_log (
    id SERIAL PRIMARY KEY,
    tabla_nombre TEXT NOT NULL,
    registro_id INTEGER NOT NULL,
    estado_freezing INTEGER NOT NULL,
    usuario_freeze INTEGER,
    fecha_freeze DATE,
    usuario_unfreeze INTEGER,
    fecha_unfreeze DATE,
    motivo_unfreeze TEXT,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (usuario_freeze) REFERENCES users (id),
    FOREIGN KEY (usuario_unfreeze) REFERENCES users (id)
);
 
CREATE TABLE logs_auditoria (
    id_log UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    fecha_hora TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    id_usuario INTEGER NOT NULL,
    tipo_accion TEXT NOT NULL CHECK (tipo_accion IN ('INSERT', 'UPDATE', 'DELETE')),
    tabla_afectada TEXT NOT NULL,
    record_id INTEGER,
    old_value TEXT,
    new_value TEXT,
    FOREIGN KEY (id_usuario) REFERENCES users (id)
);
 
CREATE TABLE envios_repuestos (
    id SERIAL PRIMARY KEY,
    numero_remito TEXT UNIQUE,  -- NULL = borrador sin remito (#338)
    fecha_envio DATE NOT NULL,
    fecha_recepcion DATE,
    estado TEXT DEFAULT 'PENDIENTE',
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    estado_envio TEXT DEFAULT 'ENVIADO',
    is_frozen BOOLEAN DEFAULT TRUE,
    fecha_recepcion_dml TIMESTAMP,
    usuario_recepcion_id INTEGER,
    tipo_entrega TEXT DEFAULT 'REPUESTOS',
    FOREIGN KEY (usuario_recepcion_id) REFERENCES users (id)
);
 
CREATE TABLE envios_repuestos_detalles (
    id SERIAL PRIMARY KEY,
    envio_id INTEGER NOT NULL,
    codigo_repuesto TEXT NOT NULL,
    cantidad INTEGER NOT NULL,
    descripcion TEXT,             -- la que escribe RAYPAC si el repuesto no está en la matriz (#57)
    cantidad_recibida INTEGER,    -- lo que DML contó al recibir; NULL hasta la recepción (#57)
    FOREIGN KEY (envio_id) REFERENCES envios_repuestos (id) ON DELETE CASCADE
);

-- Pedidos de repuestos de RAYPAC a DML (#341).
-- estado: PEDIDO -> EN_PREPARACION -> ENVIADO -> RECIBIDO (#342), o CANCELADO.
CREATE TABLE pedidos_repuestos (
    id SERIAL PRIMARY KEY,
    estado TEXT NOT NULL DEFAULT 'PEDIDO',
    observaciones TEXT,
    creado_por INTEGER,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    numero_remito TEXT UNIQUE,    -- remito de DML al enviar (#342)
    fecha_envio TIMESTAMPTZ,
    enviado_por INTEGER,
    fecha_recepcion TIMESTAMPTZ,  -- cuando RAYPAC confirma la recepción (#342)
    recibido_por INTEGER,
    FOREIGN KEY (creado_por) REFERENCES users (id),
    FOREIGN KEY (enviado_por) REFERENCES users (id),
    FOREIGN KEY (recibido_por) REFERENCES users (id)
);

CREATE TABLE pedidos_repuestos_detalles (
    id SERIAL PRIMARY KEY,
    pedido_id INTEGER NOT NULL,
    codigo_repuesto TEXT NOT NULL,
    cantidad INTEGER NOT NULL CHECK (cantidad > 0),
    cantidad_enviada INTEGER,     -- lo que DML mandó (puede ser menos que lo pedido, #342)
    cantidad_recibida INTEGER,    -- lo que RAYPAC contó al recibir; NULL hasta la recepción (#342)
    FOREIGN KEY (pedido_id) REFERENCES pedidos_repuestos (id) ON DELETE CASCADE
);
 
-- dml_fichas: depende de raypac_entries.
-- La FK a tickets(id) (columna ticket_id) es circular con tickets,
-- que a su vez depende de dml_fichas(id) -> se agrega al final con ALTER TABLE.
CREATE TABLE dml_fichas (
    id SERIAL PRIMARY KEY,
    numero_ficha INTEGER UNIQUE,  -- #407: NULL hasta que se envía a RAYPAC
    raypac_id INTEGER NOT NULL,
    fecha_ingreso DATE,
    tecnico TEXT NOT NULL,
    numero_ticket TEXT UNIQUE,
    observaciones TEXT,
    diagnostico_inicial TEXT,
    diagnostico_reparacion TEXT,
    estado_reparacion TEXT DEFAULT 'A LA ESPERA DE REVISIÓN',
    n_ciclos INTEGER,
    mecanizado_adic TEXT,
    horas_adic REAL,
    mano_de_obra TEXT,  -- #331: una opción de la lista MANO_DE_OBRA (Admin → Listas, #414)
    tipo_trabajo TEXT NOT NULL DEFAULT 'REPARACIÓN',
    tecnico_resp TEXT NOT NULL,
    fecha_egreso DATE,
    numero_remito_salida TEXT,
    is_closed BOOLEAN NOT NULL DEFAULT FALSE,
    closed_at DATE,
    ticket_enviado INTEGER DEFAULT 0,
    ficha_generada INTEGER DEFAULT 0,
    pdf_ficha BYTEA,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    fecha_entrega_cliente TIMESTAMP,
    recibido_por TEXT,
    enviada_raypac_at TIMESTAMP,  -- #333: "Enviar a RAYPAC"; se cierra con el OK de RAYPAC
    numero_factura TEXT,  -- #372: seguimiento del pago, se edita en /dml/entregadas
    pago_raypac TEXT NOT NULL DEFAULT 'DEBE',  -- #372/#439: 'DEBE' / 'PAGADO' / 'SIN COSTO' / 'EN GARANTÍA'
    pago_tecnico TEXT NOT NULL DEFAULT 'DEBE',  -- #372/#439: 'DEBE' / 'PAGADO' / 'SIN COSTO' / 'EN GARANTÍA'
    ticket_id INTEGER,
    FOREIGN KEY (raypac_id) REFERENCES raypac_entries (id) ON DELETE CASCADE
);
 
CREATE TABLE estado_general (
    id SERIAL PRIMARY KEY,
    ficha_id INTEGER NOT NULL UNIQUE,
    estado_equipo estado_equipo_enum,
    carcaza estado_carcaza_enum,
    cubre_feedwheel estado_cubre_feedwheel_enum,
    mango estado_mango_enum,
    botones estado_botones_enum,
    motor_arrastre estado_motor_arrastre_enum,
    motor_sellado estado_motor_sellado_enum,
    cuchilla estado_cuchilla_enum,
    servo estado_servo_enum,
    rueda_arrastre estado_rueda_arrastre_enum,
    resorte_manija estado_resorte_manija_enum,
    otros TEXT,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (ficha_id) REFERENCES dml_fichas (id) ON DELETE CASCADE
);
 
CREATE TABLE dml_partes (
    id SERIAL PRIMARY KEY,
    ficha_id INTEGER NOT NULL,
    nombre_parte TEXT NOT NULL,
    estado TEXT NOT NULL,              -- estado actual (lo edita el técnico)
    estado_ticket TEXT,                -- #430: el del ticket, no cambia
    FOREIGN KEY (ficha_id) REFERENCES dml_fichas (id) ON DELETE CASCADE
);
 
CREATE TABLE dml_repuestos (
    id SERIAL PRIMARY KEY,
    ficha_id INTEGER NOT NULL,
    codigo_repuesto TEXT NOT NULL,
    descripcion TEXT,
    cantidad INTEGER NOT NULL DEFAULT 1,
    cantidad_utilizada INTEGER DEFAULT 1,
    estado_repuesto TEXT DEFAULT 'INSPECCIONADO',
    en_stock INTEGER DEFAULT 0,
    en_falta INTEGER DEFAULT 0,
    parte TEXT,                        -- #431: nombre de la parte, 'SIN PARTE' (Otros) o NULL (de antes del #431)
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (ficha_id) REFERENCES dml_fichas (id) ON DELETE CASCADE
);

CREATE TABLE repuestos_faltantes (
    id SERIAL PRIMARY KEY,
    ficha_id INTEGER NOT NULL,
    codigo_repuesto TEXT NOT NULL,
    descripcion TEXT,
    cantidad INTEGER NOT NULL,
    fecha_falta TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    fecha_llegada DATE,
    FOREIGN KEY (ficha_id) REFERENCES dml_fichas (id) ON DELETE CASCADE
);
 
CREATE TABLE mail_log (
    id SERIAL PRIMARY KEY,
    ficha_id INTEGER,
    recipient TEXT NOT NULL,
    subject TEXT,
    body TEXT,
    sent_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    status TEXT DEFAULT 'sent',
    FOREIGN KEY (ficha_id) REFERENCES dml_fichas (id)
);
 
-- tickets: depende de dml_fichas y raypac_entries
CREATE TABLE tickets (
    id SERIAL PRIMARY KEY,
    numero_ticket TEXT UNIQUE NOT NULL,
    ficha_id INTEGER,
    numero_serie TEXT NOT NULL,
    estado TEXT DEFAULT 'ACTIVO',
    fecha_creacion TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    fecha_cierre DATE,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    raypac_id INTEGER,
    fecha_ingreso TEXT,
    tecnico_responsable TEXT,
    observaciones TEXT,
    estado_equipo TEXT DEFAULT 'BUENO',
    carcaza TEXT DEFAULT 'BUENO',
    cubre_feedwheel TEXT DEFAULT 'BUENO',
    mango TEXT DEFAULT 'BUENO',
    botones TEXT DEFAULT 'BUENO',
    motor_arrastre TEXT DEFAULT 'BUENO',
    motor_sellado TEXT DEFAULT 'BUENO',
    cuchilla TEXT DEFAULT 'BUENO',
    servo TEXT DEFAULT 'BUENO',
    rueda_arrastre TEXT DEFAULT 'BUENO',
    resorte_manija TEXT DEFAULT 'BUENO',
    otros TEXT DEFAULT 'BUENO',
    -- #409: partes que se sumaron de la ficha modelo del cliente (ver PARTES_EQUIPO en config.py)
    base_negra TEXT,
    base_metalica TEXT,
    porta_bateria TEXT,
    bateria TEXT,
    cover TEXT,
    wear_plate TEXT,
    plaqueta_base TEXT,
    placa_digital_carcaza TEXT,
    platina_soldado_arriba TEXT,
    platina_soldado_abajo TEXT,
    platina_rueda_arrastre TEXT,
    tornillos TEXT,
    FOREIGN KEY (ficha_id) REFERENCES dml_fichas (id) ON DELETE CASCADE,
    FOREIGN KEY (raypac_id) REFERENCES raypac_entries (id)
);
 
CREATE TABLE ticket_historial (
    id SERIAL PRIMARY KEY,
    ticket_id INTEGER NOT NULL,
    estado_anterior TEXT,
    estado_nuevo TEXT NOT NULL,
    motivo TEXT,
    usuario_id INTEGER,
    fecha TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (ticket_id) REFERENCES tickets (id) ON DELETE CASCADE,
    FOREIGN KEY (usuario_id) REFERENCES users (id)
);
 
-- #171: cada cambio de estado_reparacion de una ficha, para mostrarle
-- a RAYPAC por qué estados pasó la máquina. Se registra desde dml_new(),
-- dml_edit() y dml_close() - las fichas anteriores a esta tabla no tienen
-- historial (los cambios viejos nunca se guardaron).
CREATE TABLE dml_fichas_historial (
    id SERIAL PRIMARY KEY,
    ficha_id INTEGER NOT NULL,
    estado TEXT NOT NULL,
    usuario_id INTEGER,
    fecha TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (ficha_id) REFERENCES dml_fichas (id) ON DELETE CASCADE,
    FOREIGN KEY (usuario_id) REFERENCES users (id)
);

-- FK circular: dml_fichas.ticket_id -> tickets(id)
-- (tickets no existía todavía cuando se creó dml_fichas)
ALTER TABLE dml_fichas ADD CONSTRAINT fk_dml_fichas_ticket_id
    FOREIGN KEY (ticket_id) REFERENCES tickets (id);