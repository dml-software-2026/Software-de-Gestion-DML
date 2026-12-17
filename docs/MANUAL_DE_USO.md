# Manual de uso — Software de Gestión DML

Actualizado al 14/12/2026.

## Primeros pasos

El sistema sigue cada máquina desde que RAYPAC la envía a DML hasta que vuelve reparada, y también los repuestos que van y vienen entre las dos empresas. Se usa desde el navegador, en la computadora o en el celular.

### Entrar

1. Abrí la dirección del sistema que te pasó DML.
2. Escribí tu mail y tu contraseña, y tocá **Ingresar**. El ojito del campo de contraseña la muestra u oculta.
3. Si te equivocás 5 veces seguidas, ese usuario queda bloqueado 15 minutos. Esperá y probá de nuevo.

Para salir: tocá tu nombre arriba a la derecha y elegí **Cerrar Sesión**.

### Los cuatro usuarios

Cada persona entra con un usuario de uno de estos tipos, y ve solo lo que le corresponde.

| Usuario | Quién lo usa | Qué hace |
| --- | --- | --- |
| RAYPAC | Personal de RAYPAC (casa matriz) | Carga las máquinas que manda a reparar, envía y pide repuestos, recibe las máquinas reparadas |
| Técnico | Técnico de DML | Recibe las máquinas, arma el ticket y la ficha, repara, cierra la ficha; prepara pedidos |
| Repuestos | Depósito de DML | Maneja el stock, recibe los envíos de repuestos y prepara pedidos |
| ADMIN | Responsable de DML | Ve todo, y además maneja usuarios, avisos por mail, listas y backups |

### Moverse por el sistema

- **Barra de arriba:** Inicio, RAYPAC, Envíos, Pedidos, Tickets, Fichas ST, Entregadas, Stock y Estadísticas, en el orden en que una máquina recorre el sistema. Cada usuario ve solo las secciones que usa. En el celular, la barra se abre con el botón de las tres rayas.
- **Inicio:** tiene una tarjeta por sección. RAYPAC tiene además dos accesos rápidos: **Nuevo Ingreso RAYPAC** y **Nuevo Envío de Repuestos**.
- **Atrás:** el botón arriba a la izquierda vuelve a la pantalla anterior. Si abriste el sistema en una pestaña nueva, va al Inicio.
- **Mensajes:** después de guardar algo aparece un cartel arriba, verde si salió bien y rojo si hubo un problema. Leelo: dice qué pasó y qué falta.

### La campanita de novedades

La campanita, arriba a la derecha, avisa lo que llegó y todavía no abriste. El número rojo dice cuántas novedades hay; tocala para verlas y entrar a cada una.

- **Técnico y ADMIN:** máquinas que RAYPAC envió y DML todavía no recibió, envíos de repuestos de RAYPAC sin recibir y pedidos de repuestos nuevos.
- **Repuestos:** envíos de repuestos de RAYPAC que todavía no se recibieron, y pedidos nuevos.
- **RAYPAC:** pedidos de repuestos que DML ya le envió y todavía no se recibieron.

Además de la campanita, el sistema manda avisos por mail a las direcciones que carga ADMIN (ver la guía para ADMIN).

## El recorrido de una máquina

Toda máquina sigue los mismos 8 pasos: RAYPAC la carga y la envía, DML la recibe, la repara y la devuelve, y RAYPAC confirma que la recibió. Los nombres en negrita de las guías son los botones que hay que tocar en cada paso.

1. **RAYPAC** carga el ingreso (**Nuevo Ingreso RAYPAC**).
2. **RAYPAC** lo freeza con el remito y lo envía (**Freezar y Enviar a ST**).
3. **DML** recibe la máquina (**Dar de Alta en DML**).
4. **DML** crea el ticket (**Crear Ticket**).
5. **DML** crea la ficha (**Crear Ficha DML**).
6. **DML** repara y completa la ficha (**Guardar Cambios**).
7. **DML** filma el video de la máquina andando y la devuelve (**Enviar a RAYPAC**).
8. **RAYPAC** confirma que la recibió (**Confirmar recepción**).

Cada paso se habilita cuando termina el anterior: por ejemplo, no se puede crear el ticket hasta que DML dio de alta la máquina. En la ficha, la vista del ticket y el ingreso de RAYPAC hay una barra de progreso que muestra en qué paso está.

### Estados de la reparación

Mientras DML la repara, la ficha pasa por estos estados. Los dos últimos los pone el sistema solo.

| Estado | Qué significa |
| --- | --- |
| A LA ESPERA DE REVISIÓN | La ficha se acaba de crear y nadie la revisó todavía |
| EN REPARACIÓN | El técnico está trabajando en la máquina |
| A LA ESPERA DE REPUESTOS | Falta un repuesto para seguir |
| A LA ESPERA DE APROBACIÓN DE PRESUPUESTO | Se mandó un presupuesto y se espera la respuesta |
| REPARADA | La reparación terminó, pero todavía falta filmar el video de la máquina funcionando |
| MÁQUINA LISTA PARA RETIRAR | El video ya está filmado y DML tocó **Enviar a RAYPAC** |
| MÁQUINA ENTREGADA | RAYPAC tocó **Confirmar Recepción**: la ficha queda cerrada |

Desde MÁQUINA LISTA PARA RETIRAR ya no se puede volver a un estado anterior. Si hace falta, lo corrige ADMIN.

## Guía para RAYPAC

RAYPAC carga cada máquina que manda a reparar, la envía con su remito y, cuando vuelve, confirma que la recibió. También envía y pide repuestos a DML.

### Cargar una máquina nueva

1. En el Inicio tocá **Nuevo Ingreso RAYPAC** (o, en la sección RAYPAC, **Nuevo Ingreso**).
2. Completá los campos con asterisco: fecha, tipo de solicitud (reparación o presupuesto), cliente, N° de serie, modelo, tipo de máquina y comercial responsable. El mail del comercial se completa solo.
3. **Cliente:** escribí y elegí de la lista. Si es un cliente nuevo, el sistema pregunta si lo guarda para la próxima.
4. **Modelo OTRA:** usala cuando no se envía una máquina sino, por ejemplo, un cargador o una batería suelta. Aparece un campo para escribir qué se envía.
5. Contacto y mail del cliente son opcionales, pero conviene cargarlos: al mail del cliente le llega el número de ticket, para consultar por su máquina con el comercial. Estos dos datos los ven solo RAYPAC y ADMIN.
6. Tocá **Crear**. Si ese N° de serie ya entró antes, el sistema lo avisa, pero deja guardar igual.

### Enviar la máquina a DML

1. Abrí el ingreso (sección **RAYPAC** → **Ver**).
2. En **Freezar y Enviar a ST**, escribí el número del remito y confirmá. Alcanza con el número (por ejemplo, 4321): el sistema lo completa como 00001-00004321.
3. Desde ese momento el ingreso queda **freezado**: ya no se puede editar y DML lo ve como enviado.

Si te equivocaste en algo después de freezar, pedile a ADMIN que lo desfreeze: necesita los últimos 4 dígitos del remito.

### Seguir el estado de una máquina

- En la sección **RAYPAC**, cada ingreso muestra si ya llegó a DML (columna Envío a DML) y en qué estado está su ficha. Se puede buscar por cliente, N° de serie o comercial, y bajar la lista con **Descargar Excel**.
- En **Fichas ST** y **Tickets** se ve el detalle de cada reparación. En Tickets, la columna Cliente permite buscar también por cliente.
- **Estadísticas** muestra el uso de repuestos y las reparaciones.
- Una ficha en **REPARADA** todavía no está lista: falta que DML filme el video de la máquina funcionando. Está lista para retirar cuando pasa a MÁQUINA LISTA PARA RETIRAR.

### Recibir una máquina reparada

Cuando DML termina, la ficha queda en MÁQUINA LISTA PARA RETIRAR y al comercial le llega un mail.

1. Entrá a **Entregadas** (o abrí la ficha).
2. Tocá **Confirmar recepción**.
3. Cargá la fecha de entrega y el nombre de quien la recibió (obligatorios), y si querés, observaciones.
4. Confirmá. La ficha pasa a MÁQUINA ENTREGADA y queda cerrada. Su historial termina en RECIBIDA POR RAYPAC, con el nombre de quien la recibió.

### Enviar repuestos a DML

1. En el Inicio tocá **Nuevo Envío de Repuestos** (o en **Envíos**, **Enviar repuestos**).
2. Elegí los repuestos y la cantidad de cada uno. **Solo seleccionados** muestra únicamente los que marcaste.
3. Tocá **Guardar envío**. Queda como borrador: se puede editar mientras no se envíe.
4. Cuando sale de RAYPAC, abrilo y tocá **Freezar y marcar como enviado**, con el remito. DML lo recibe y lo carga en su stock.

En **Envíos**, RAYPAC ve por defecto todos sus envíos, también los que DML ya recibió. El selector **Pendientes** / **Todos (con recibidos)** cambia la vista. DML ve por defecto solo los pendientes.

### Pedir repuestos a DML

1. En **Pedidos**, tocá **Nuevo pedido**.
2. Elegí los repuestos del stock de DML y la cantidad. Podés agregar observaciones.
3. Tocá **Enviar pedido**. Mientras DML no lo envió, lo podés **Editar** o **Cancelar pedido**.
4. Cuando DML lo envía, te llega a la campanita. Al recibirlo, abrí el pedido y tocá **Confirmar recepción**.

Estados de un pedido: Pedido → En preparación en DML → Enviado → Recibido en RAYPAC (o Cancelado).

### Cambiar tu contraseña

Tocá tu nombre arriba a la derecha → **Cambiar mi contraseña**. Tiene que tener al menos 6 caracteres.

## Guía para el técnico de DML

El técnico recibe cada máquina, abre su ticket y su ficha, la repara y la devuelve a RAYPAC. La campanita avisa cuando RAYPAC envía una máquina.

### Recibir la máquina

1. Abrí la máquina desde la campanita o desde la sección **RAYPAC** → **Ver**.
2. Revisá que coincida con lo que llegó y tocá **Dar de Alta en DML**.

### Crear el ticket

1. En el mismo ingreso tocá **Ir a crear ticket** (o, en la lista de RAYPAC, **Crear Ticket**).
2. Elegí el **Técnico ST Responsable** (obligatorio) y la fecha de ingreso. La lista de técnicos la maneja ADMIN en Admin → Listas.
3. Marcá el estado de cada una de las 23 partes del equipo, en el orden de la ficha modelo (carcaza naranja, base negra, mango, botones, batería, motores, cuchilla, platinas, rueda de arrastre, etc.). Si el modelo es OTRA, todas arrancan en NO APLICA. En **Otros** podés escribir lo que no esté en la lista.
4. Tocá **Crear Ticket**. El ticket toma el número de serie (por ejemplo, TK-ABC123) y le llega por mail al cliente, si RAYPAC cargó su mail.
5. Para pegar en la máquina, abrí el ticket y tocá **Imprimir Solapa/Etiqueta**.

### Crear y completar la ficha

1. Desde el ticket tocá **Crear Ficha DML**. La ficha se crea sin número (dice "N° de ficha sin asignar") y se abre directamente para editarla. El número se asigna al enviarla a RAYPAC.
2. Completá lo que vayas sabiendo y tocá **Guardar Cambios** cada vez:
   - **Estado de la Reparación** (ver la tabla de estados en "El recorrido de una máquina"). Cuando terminás de reparar, ponela en **REPARADA**: quiere decir que falta filmar el video.
   - **Diagnóstico de Reparación**, después de reparar (mínimo 10 caracteres).
   - Estado de cada parte, Nº de ciclos, horas adicionales, mecanizado y **Mano de Obra**.
   - Una parte que todavía no revisaste dejala en **— Sin revisar —**: se guarda como POR INSPECCIONAR.
   - **Número de Remito de Salida**: el remito con el que la máquina vuelve a RAYPAC.
3. **Repuestos Utilizados:** escribí el código y la cantidad y tocá **Agregar**. Se descuentan del stock de DML. Si no alcanza el stock, el sistema avisa: si tocás **Agregar de todas formas**, el repuesto queda EN FALTA y no se descuenta. Antes de agregar un repuesto, la ficha se guarda sola.
4. Un repuesto mal cargado se puede **Eliminar**, o **Mover a Stock** si no se usó y vuelve al depósito.

### Devolver la máquina a RAYPAC

1. Filmá el video de la máquina funcionando.
2. Abrí la ficha y tocá **Enviar a RAYPAC**. MÁQUINA LISTA PARA RETIRAR no se elige a mano en el estado: la pone el sistema con este botón.
3. El sistema revisa que estén el remito de salida, el diagnóstico y el técnico, que haya al menos una parte revisada o un repuesto cargado, y que no quede ningún repuesto EN FALTA. Si falta algo, lo lista en rojo.
4. Si está todo, la ficha recibe su número (el siguiente al último asignado), pasa a MÁQUINA LISTA PARA RETIRAR, el ticket se cierra y al comercial le llega un mail.

Hasta que RAYPAC confirme la recepción, la ficha se puede seguir editando. Después queda bloqueada: para corregirla, RAYPAC o ADMIN la desbloquean con los últimos 4 dígitos del remito de salida.

### PDF de la ficha

En la ficha, **Descargar PDF** baja el informe para imprimir o mandar. **Recibir PDF por mail** te lo manda a tu casilla. Mientras la ficha no tiene número, el archivo se llama con el ticket (FICHA\_TK-….pdf).

### Seguimiento del pago

En **Entregadas**, el técnico y ADMIN cargan en cada ficha el N° de factura y si están pagos el trabajo a RAYPAC y al técnico (DEBE o PAGADO). RAYPAC no ve estas columnas.

### Pedidos de repuestos y envíos

El técnico también prepara los pedidos de RAYPAC y puede recibir envíos de repuestos: se hace igual que en la guía de Repuestos.

## Guía para Repuestos de DML

Repuestos maneja el stock del depósito de DML: recibe lo que manda RAYPAC y prepara lo que RAYPAC pide. El técnico puede hacer estas mismas tareas.

### Consultar y corregir el stock

- En **Stock** se ve cada repuesto con su cantidad. Los botones de arriba cambian entre el stock de DML y el de RAYPAC. Se puede buscar por código o descripción y bajar la lista con **Descargar Excel**.
- **Ubicación:** el lugar del repuesto en el depósito (por ejemplo, un estante). Se cambia directo en la lista.
- **+ Nuevo Repuesto** da de alta un código que no existe. **Editar** corrige la cantidad o los datos de uno.
- Borrar un repuesto lo puede hacer solo ADMIN.
- Cuando un repuesto baja a 2, a 1 o a 0 unidades, el sistema manda un mail de alerta a las direcciones que carga ADMIN. Sale una sola vez por nivel: si el stock se corrige y queda igual, no se repite.
- En **Fichas ST** podés consultar las fichas, sin editarlas. Una ficha en **REPARADA** ya está reparada, pero todavía falta filmar el video antes de devolverla a RAYPAC.

### Recibir un envío de repuestos de RAYPAC

1. Abrí el envío desde la campanita o desde **Envíos** → Repuestos enviados.
2. Compará lo que llegó con el remito y cargá la cantidad recibida de cada repuesto, si alguna no coincide.
3. Completá la **Ubicación** en el depósito de cada repuesto que llegó.
4. Tocá **Dar Ingreso en DML**. Lo recibido se suma al stock de DML.

### Preparar y enviar un pedido de RAYPAC

1. Abrí el pedido desde la campanita o desde **Pedidos** → **Ver**.
2. **Descargar PDF** baja la lista de lo pedido con la ubicación de cada repuesto, para armarlo en el depósito.
3. Opcional: tocá **Marcar en preparación** para que RAYPAC vea que ya se está armando.
4. Tocá **Enviar a RAYPAC**. Cargá el **Remito de DML** y, en **Se envía**, cuánto mandás de cada repuesto (la tabla muestra cuánto se pidió y cuánto hay).
5. Confirmá. Lo enviado se descuenta del stock de DML y a RAYPAC le llega el aviso.

## Guía para ADMIN

ADMIN puede hacer todo lo de los otros usuarios y además maneja la configuración del sistema desde el menú **Admin** de la barra.

### Usuarios y contraseñas

1. **Admin** → **Usuarios** → **Nuevo Usuario**.
2. Cargá el mail, el nombre, una contraseña provisoria (mínimo 6 caracteres) y el tipo de usuario (rol).
3. Al guardar, el sistema muestra la contraseña una sola vez: pasala a la persona.

- **Editar** cambia el nombre, el rol o la contraseña de un usuario.
- **Desactivar** le corta el acceso sin borrar nada de lo que cargó. Los desactivados quedan en una lista aparte y se pueden volver a **Activar**.
- Solo RAYPAC puede cambiar su propia contraseña. Las de DML las maneja ADMIN.

### Avisos por mail

En **Admin** → **Notificaciones por mail** se elige quién recibe cada aviso. Para cada tipo, agregá un mail (y si querés, un nombre). Cada destinatario se puede pausar con su casilla o eliminar.

| Aviso | Cuándo sale |
| --- | --- |
| Nuevo pedido o máquina ingresada | RAYPAC envía una máquina, un pedido o un envío de repuestos |
| Máquina lista para retirar (copia) | DML envía una ficha a RAYPAC (el comercial lo recibe siempre) |
| Recepción de repuestos en DML | DML recibe un envío de repuestos (aviso a RAYPAC) |
| Pedido de repuestos enviado por DML | DML envía un pedido (aviso a RAYPAC) |
| Stock bajo | Un repuesto baja a 2, a 1 o a 0 unidades |
| Backup semanal | Llega el backup automático de cada semana |

Si un aviso no le llega a nadie, lo primero es revisar que su tipo tenga al menos un mail activo en esta pantalla.

### Listas de los desplegables

En **Admin** → **Listas** se manejan las opciones de los desplegables, con una pestaña por lista: Comerciales de RAYPAC (con su mail), Técnicos de DML, Mano de obra, Modelos de máquina y Tipos de máquina. Cada pestaña muestra cuántas opciones activas tiene.

- Para sumar una opción: escribila (en Comerciales, también el mail) y tocá **Agregar**. No se pueden repetir. Los modelos y los tipos se guardan en mayúscula.
- El lápiz edita una opción. Las flechas cambian el orden en que aparecen en el desplegable.
- **Dar de baja** la saca del desplegable. Los ingresos, tickets y fichas que ya la tenían la siguen mostrando, marcada como dato anterior o dado de baja, y se puede volver a **Activar**.
- El modelo **OTRA** y el tipo **OTRO** son fijos: no se cargan en las listas y OTRA aparece siempre primera.

### Backup

- **Admin** → **Backup de datos** → **Descargar backup** baja un .zip con todos los datos: planillas que se abren con Excel y un archivo para restaurar el sistema completo.
- Además, cada semana llega un backup automático por mail a los destinatarios de "Backup semanal".
- El archivo tiene datos de clientes y contraseñas cifradas: guardalo en un lugar seguro y no lo compartas.

### Otras tareas de ADMIN

- **Fichas en REPARADA:** la reparación terminó, pero falta filmar el video de la máquina funcionando. Con el video filmado, se toca **Enviar a RAYPAC** y la ficha pasa a MÁQUINA LISTA PARA RETIRAR.
- **Desfreezar un ingreso de RAYPAC:** en el ingreso, **Desfreezar Definitivamente** con los últimos 4 dígitos del remito. Vuelve a quedar editable.
- **Desbloquear una ficha ya recibida:** con los últimos 4 dígitos del remito de salida o con tu propia contraseña.
- **Cargar stock desde la planilla:** reemplaza el stock de DML con la planilla del cliente. Lo que se haya movido en el sistema después de la fecha de la planilla se pierde, así que descargá un backup antes.

## Preguntas frecuentes

| Problema | Qué hacer |
| --- | --- |
| No veo una sección o un botón | Cada usuario ve solo lo suyo. Si te falta algo que necesitás, pedile a ADMIN que revise tu rol |
| "Demasiados intentos fallidos" al entrar | Esperá 15 minutos y probá de nuevo. Si no recordás la contraseña, ADMIN te pone una nueva |
| "La página quedó vieja y no se guardó nada" | La página estuvo abierta mucho tiempo. Volvé a cargar los datos y guardá de nuevo |
| No puedo crear el ticket | El ingreso tiene que estar freezado por RAYPAC y dado de alta en DML |
| No puedo enviar la ficha a RAYPAC | Leé la lista en rojo: falta el remito de salida, el diagnóstico, el técnico, o hay un repuesto EN FALTA |
| RAYPAC se equivocó en un ingreso ya freezado | ADMIN lo desfreeza con los últimos 4 dígitos del remito, se corrige y se vuelve a freezar |
| Hay que corregir una ficha que RAYPAC ya recibió | RAYPAC o ADMIN la desbloquean con los últimos 4 dígitos del remito de salida |
| No llega un mail del sistema | Revisá la carpeta de spam. Si sigue sin llegar, ADMIN revisa que ese aviso tenga tu mail en Notificaciones por mail |
| El cliente quiere saber cómo va su máquina | Al crear el ticket le llega un mail con su número de ticket. Con ese número consulta a su comercial, que ve el estado en el sistema |
| Un comercial, técnico, modelo o tipo de máquina nuevo no aparece en el desplegable | ADMIN lo agrega en Admin → Listas |
