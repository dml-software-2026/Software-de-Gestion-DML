# Manual de uso — Software de Gestión DML

<!--
CÓMO ESTÁ ARMADO ESTE ARCHIVO (#428). El botón "Manual de uso" (#429) arma
con este archivo un manual para cada usuario, con solo lo que hace ese
usuario:

- Un bloque empieza con un renglón "usuarios: ROL, ROL" y termina con uno
  "/usuarios", los dos escritos como comentario HTML (mirá cualquier bloque
  de abajo). Lo de adentro lo ven solo esos usuarios. Los roles son los del
  sistema: RAYPAC, DML_ST (técnico), DML_REPUESTOS (repuestos) y ADMIN.
- Lo que no está dentro de ningún bloque lo ven todos.
- ADMIN ve el manual completo, con todos los bloques.
- Los bloques no se anidan, y cada marca va sola en su renglón.
- Para los demás usuarios, un texto no puede contar lo que hacen los otros:
  por ejemplo, el manual de RAYPAC no dice qué puede hacer ADMIN.

services/manual.py (manual_de) hace este filtrado y tests/test_manual.py
revisa que ningún manual traiga lo de otro usuario.
-->

Actualizado al 15/12/2026.

## Primeros pasos

El sistema sigue cada máquina desde que RAYPAC la envía a DML hasta que vuelve reparada, y también los repuestos que van y vienen entre las dos empresas. Se usa desde el navegador, en la computadora o en el celular.

### Entrar

1. Abrí la dirección del sistema que te pasó DML.
2. Escribí tu mail y tu contraseña, y tocá **Ingresar**. El ojito del campo de contraseña la muestra u oculta.
3. Si te equivocás 5 veces seguidas, ese usuario queda bloqueado 15 minutos. Esperá y probá de nuevo.

Para salir: tocá tu nombre arriba a la derecha y elegí **Cerrar Sesión**.

### Tu usuario

<!-- usuarios: RAYPAC -->
Entrás con el usuario de **RAYPAC**: cargás las máquinas que mandás a reparar, las enviás a DML, seguís cómo va la reparación y confirmás que volvieron. También enviás y pedís repuestos a DML.
<!-- /usuarios -->

<!-- usuarios: DML_ST -->
Entrás con el usuario **Técnico** de DML: recibís las máquinas que manda RAYPAC, armás el ticket y la ficha de cada una, la reparás y la devolvés. También manejás los repuestos del depósito: el stock, los envíos que llegan de RAYPAC y los pedidos que hace RAYPAC.
<!-- /usuarios -->

<!-- usuarios: DML_REPUESTOS -->
Entrás con el usuario **Repuestos** de DML: manejás el stock del depósito, recibís los envíos de repuestos que manda RAYPAC y preparás los pedidos que hace RAYPAC. También podés consultar los tickets, las fichas y las estadísticas.
<!-- /usuarios -->

<!-- usuarios: ADMIN -->
Cada persona entra con un usuario de uno de estos tipos, y ve solo lo que le corresponde. El manual de cada uno tiene solo lo suyo; este, el de ADMIN, tiene todo.

| Usuario | Quién lo usa | Qué hace |
| --- | --- | --- |
| RAYPAC | Personal de RAYPAC (casa matriz) | Carga las máquinas que manda a reparar, envía y pide repuestos, recibe las máquinas reparadas |
| Técnico | Técnico de DML | Recibe las máquinas, arma el ticket y la ficha, repara y devuelve; maneja stock, envíos y pedidos de repuestos |
| Repuestos | Depósito de DML | Maneja el stock, recibe los envíos de repuestos y prepara pedidos |
| ADMIN | Responsable de DML | Ve todo y puede hacer todo, y además maneja usuarios, avisos por mail, listas y backups |

La tabla de qué puede hacer cada uno en cada sección está en la guía para ADMIN.
<!-- /usuarios -->

### Moverse por el sistema

<!-- usuarios: RAYPAC, DML_ST -->
- **Barra de arriba:** Inicio, RAYPAC, Envíos, Pedidos, Tickets, Fichas ST, Entregadas, Stock y Estadísticas, en el orden en que una máquina recorre el sistema. En el celular, la barra se abre con el botón de las tres rayas.
<!-- /usuarios -->
<!-- usuarios: DML_REPUESTOS -->
- **Barra de arriba:** Inicio, Envíos, Pedidos, Tickets, Fichas ST, Stock y Estadísticas. En el celular, la barra se abre con el botón de las tres rayas.
<!-- /usuarios -->
<!-- usuarios: ADMIN -->
- **Barra de arriba:** Inicio, RAYPAC, Envíos, Pedidos, Tickets, Fichas ST, Entregadas, Stock, Estadísticas y el menú **Admin**, en el orden en que una máquina recorre el sistema. Cada usuario ve solo las secciones que usa. En el celular, la barra se abre con el botón de las tres rayas.
<!-- /usuarios -->
- **Inicio:** tiene una tarjeta por sección.
<!-- usuarios: RAYPAC -->
- **Accesos rápidos:** en el Inicio están también **Nuevo Ingreso RAYPAC** y **Nuevo Envío de Repuestos**.
<!-- /usuarios -->
<!-- usuarios: ADMIN -->
- **Accesos rápidos:** en el Inicio están también **Nuevo Ingreso RAYPAC** y **Nuevo Envío de Repuestos**, los mismos que ve RAYPAC.
<!-- /usuarios -->
- **Manual de uso:** el botón de arriba a la derecha baja este manual en PDF, con solo lo que hace tu usuario.
- **Atrás:** el botón arriba a la izquierda vuelve a la pantalla anterior. Si abriste el sistema en una pestaña nueva, va al Inicio.
- **Mensajes:** después de guardar algo aparece un cartel arriba, verde si salió bien y rojo si hubo un problema. Leelo: dice qué pasó y qué falta.

### La campanita de novedades

La campanita, arriba a la derecha, avisa lo que llegó y todavía no abriste. El número rojo dice cuántas novedades hay; tocala para verlas y entrar a cada una.

<!-- usuarios: RAYPAC -->
Te avisa de los pedidos de repuestos que DML ya te envió y todavía no recibiste.
<!-- /usuarios -->
<!-- usuarios: DML_ST -->
Te avisa de las máquinas que RAYPAC envió y todavía no recibiste, de los envíos de repuestos de RAYPAC sin recibir y de los pedidos de repuestos nuevos.
<!-- /usuarios -->
<!-- usuarios: DML_REPUESTOS -->
Te avisa de los envíos de repuestos de RAYPAC que todavía no se recibieron y de los pedidos de repuestos nuevos.
<!-- /usuarios -->
<!-- usuarios: ADMIN -->
- **Técnico y ADMIN:** máquinas que RAYPAC envió y DML todavía no recibió, envíos de repuestos de RAYPAC sin recibir y pedidos de repuestos nuevos.
- **Repuestos:** envíos de repuestos de RAYPAC que todavía no se recibieron, y pedidos nuevos.
- **RAYPAC:** pedidos de repuestos que DML ya le envió y todavía no se recibieron.

Además de la campanita, el sistema manda avisos por mail a las direcciones que se cargan en **Admin** → **Notificaciones por mail** (ver "Avisos por mail" en la guía para ADMIN).
<!-- /usuarios -->

<!-- usuarios: RAYPAC, DML_ST, DML_REPUESTOS -->
Además de la campanita, el sistema manda avisos por mail. Si alguno no te llega, mirá las preguntas frecuentes.
<!-- /usuarios -->

<!-- usuarios: RAYPAC, DML_ST -->
## El recorrido de una máquina

Toda máquina sigue los mismos 8 pasos: RAYPAC la carga y la envía, DML la recibe, la repara y la devuelve, y RAYPAC confirma que la recibió. Los nombres en negrita son los botones de cada paso.

1. **RAYPAC** carga el ingreso (**Nuevo Ingreso RAYPAC**).
2. **RAYPAC** lo freeza con el remito y lo envía (**Freezar y Enviar a ST**, o **Enviar seleccionadas** para mandar varias juntas).
3. **DML** recibe la máquina (**Dar de Alta en DML**).
4. **DML** crea el ticket (**Crear Ticket**).
5. **DML** crea la ficha (**Crear Ficha DML**).
6. **DML** repara y completa la ficha (**Guardar Cambios**).
7. **DML** filma el video de la máquina andando y la devuelve (**Enviar a RAYPAC**).
8. **RAYPAC** confirma que la recibió (**Confirmar recepción**).

Cada paso se habilita cuando termina el anterior: por ejemplo, no se puede crear el ticket hasta que DML dio de alta la máquina. En la ficha, la vista del ticket y el ingreso de RAYPAC hay una barra de progreso que muestra en qué paso está.
<!-- /usuarios -->

<!-- usuarios: ADMIN -->
## El recorrido de una máquina

Toda máquina sigue los mismos 8 pasos: RAYPAC la carga y la envía, DML la recibe, la repara y la devuelve, y RAYPAC confirma que la recibió. Los nombres en negrita son los botones de cada paso. ADMIN puede hacer cualquiera de ellos.

1. **RAYPAC** carga el ingreso (**Nuevo Ingreso RAYPAC**).
2. **RAYPAC** lo freeza con el remito y lo envía (**Freezar y Enviar a ST**, o **Enviar seleccionadas** para mandar varias juntas).
3. **Técnico** recibe la máquina (**Dar de Alta en DML**).
4. **Técnico** crea el ticket (**Crear Ticket**).
5. **Técnico** crea la ficha (**Crear Ficha DML**).
6. **Técnico** repara y completa la ficha (**Guardar Cambios**).
7. **Técnico** filma el video de la máquina andando y la devuelve (**Enviar a RAYPAC**).
8. **RAYPAC** confirma que la recibió (**Confirmar recepción**).

Cada paso se habilita cuando termina el anterior: por ejemplo, no se puede crear el ticket hasta que DML dio de alta la máquina. En la ficha, la vista del ticket y el ingreso de RAYPAC hay una barra de progreso que muestra en qué paso está.
<!-- /usuarios -->

## Estados de la reparación

Mientras DML la repara, la ficha pasa por estos estados. Los dos últimos los pone el sistema solo.

| Estado | Qué significa |
| --- | --- |
| A LA ESPERA DE REVISIÓN | La ficha se acaba de crear y nadie la revisó todavía |
| EN REPARACIÓN | DML está reparando la máquina |
| A LA ESPERA DE REPUESTOS | Falta un repuesto para seguir |
| A LA ESPERA DE APROBACIÓN DE PRESUPUESTO | Se mandó un presupuesto y se espera la respuesta |
| REPARADA | La reparación terminó, pero todavía falta filmar el video de la máquina funcionando |
| MÁQUINA LISTA PARA RETIRAR | El video ya está filmado y DML devolvió la máquina con **Enviar a RAYPAC** |
| MÁQUINA ENTREGADA | RAYPAC confirmó que la recibió: la ficha queda cerrada |

Desde MÁQUINA LISTA PARA RETIRAR ya no se puede volver a un estado anterior.
<!-- usuarios: ADMIN -->
Si hace falta, lo corrige ADMIN.
<!-- /usuarios -->

<!-- usuarios: RAYPAC -->
## Guía para RAYPAC

### Cargar una máquina nueva

1. En el Inicio tocá **Nuevo Ingreso RAYPAC** (o, en la sección RAYPAC, **Nuevo Ingreso**).
2. Completá los campos con asterisco: fecha, tipo de solicitud (reparación o presupuesto), cliente, N° de serie, modelo, tipo de máquina y comercial responsable. El mail del comercial se completa solo.
3. **Cliente:** escribí y elegí de la lista. Si es un cliente nuevo, el sistema pregunta si lo guarda para la próxima.
4. **Modelo OTRA:** usala cuando no se envía una máquina sino, por ejemplo, un cargador o una batería suelta. Aparece un campo para escribir qué se envía.
5. Contacto y mail del cliente son opcionales, pero conviene cargarlos: al mail del cliente le llega el número de ticket, para consultar por su máquina con el comercial. Estos dos datos son solo para RAYPAC.
6. Tocá **Crear**. Si ese N° de serie ya entró antes, el sistema lo avisa, pero deja guardar igual.

Mientras no lo freezaste, el ingreso se puede corregir con **Editar**.

Si falta un comercial, un modelo o un tipo de máquina en los desplegables, pedile a DML que lo agregue.

### Enviar una máquina a DML

1. Abrí el ingreso (sección **RAYPAC** → **Ver**).
2. En **Freezar y Enviar a ST**, escribí el número del remito y confirmá. Alcanza con el número (por ejemplo, 4321): el sistema lo completa como 00001-00004321.
3. Desde ese momento el ingreso queda **freezado**: ya no se puede editar y DML lo ve como enviado.

Si te equivocaste en algo después de freezar, pedile a DML que lo desfreeze: necesita los últimos 4 dígitos del remito.

### Enviar varias máquinas juntas, con un mismo remito

1. En la sección **RAYPAC**, tildá la casilla de cada máquina que va en el envío. Solo se pueden tildar las que todavía no se freezaron; la casilla del encabezado las tilda todas.
2. Tocá **Enviar seleccionadas**. El cartel lista las máquinas tildadas.
3. Escribí el número del remito y confirmá.
4. Se freezan todas con ese remito y a DML le llega un solo mail con todas las máquinas. Si alguna ya estaba freezada, no se envía ninguna: el sistema avisa cuál y podés volver a probar sin ella.

### Seguir el estado de una máquina

- En la sección **RAYPAC**, cada ingreso muestra si ya llegó a DML (columna Envío a DML) y en qué estado está su ficha. Se puede buscar por cliente, N° de serie o comercial, y bajar la lista con **Descargar Excel**.
- En **Fichas ST** y **Tickets** se ve el detalle de cada reparación. En Tickets, la columna Cliente permite buscar también por cliente.
- En la ficha, **Estado del equipo** muestra cada parte de la máquina con su **Estado de ticket** (cómo llegó), su **Estado actual** y el **Repuesto** que se le puso. Tocá el repuesto para ver su código, su descripción y la cantidad. Abajo, **Repuestos colocados** lista todos los repuestos de la ficha.
- **Historial de Estados**, en la ficha, muestra por qué estados pasó la máquina y cuándo.
- **Descargar PDF**, en la ficha, baja el informe de la reparación. **Recibir PDF por mail** te lo manda a tu casilla.
- **Estadísticas** muestra el uso de repuestos y las reparaciones.
- Una ficha en **REPARADA** todavía no está lista: falta que DML filme el video de la máquina funcionando. Está lista para retirar cuando pasa a MÁQUINA LISTA PARA RETIRAR.

### Recibir una máquina reparada

Cuando DML termina, la ficha queda en MÁQUINA LISTA PARA RETIRAR y al comercial le llega un mail.

1. Entrá a **Entregadas** (o abrí la ficha).
2. Tocá **Confirmar recepción**.
3. Cargá la fecha de entrega y el nombre de quien la recibió (obligatorios), y si querés, observaciones.
4. Confirmá. La ficha pasa a MÁQUINA ENTREGADA y queda cerrada. Su historial termina en RECIBIDA POR RAYPAC, con el nombre de quien la recibió.

### Corregir una ficha que ya recibiste

Una ficha cerrada no se puede editar. Si hay que corregir algo, abrila y, en **Editar la ficha recibida**, escribí los últimos 4 dígitos del remito de salida de DML y tocá **Editar**. El desbloqueo sirve para una sola edición.

### Enviar repuestos a DML

1. En el Inicio tocá **Nuevo Envío de Repuestos** (o en **Envíos**, **Enviar repuestos**).
2. Elegí los repuestos y la cantidad de cada uno. **Solo seleccionados** muestra únicamente los que marcaste.
3. Tocá **Guardar envío**. Queda como borrador: se puede editar mientras no se envíe.
4. Cuando sale de RAYPAC, abrilo y tocá **Freezar y marcar como enviado**, con el remito. DML lo recibe y lo carga en su stock.

Un envío freezado ya no se puede editar. Si te equivocaste, pedile a DML que lo desfreeze.

En **Envíos** ves por defecto todos tus envíos, también los que DML ya recibió. El selector **Pendientes** / **Todos (con recibidos)** cambia la vista.

### Pedir repuestos a DML

1. En **Pedidos**, tocá **Nuevo pedido**.
2. Elegí los repuestos del stock de DML y la cantidad. Podés agregar observaciones.
3. Tocá **Enviar pedido**. Mientras DML no lo envió, lo podés **Editar** o **Cancelar pedido**.
4. Cuando DML lo envía, te llega a la campanita. Al recibirlo, abrí el pedido y tocá **Confirmar recepción**.

Estados de un pedido: Pedido → En preparación en DML → Enviado → Recibido en RAYPAC (o Cancelado).

En **Stock** podés consultar el stock de DML y el de RAYPAC, y bajarlo con **Descargar Excel**.

### Cambiar tu contraseña

Tocá tu nombre arriba a la derecha → **Cambiar mi contraseña**. Tiene que tener al menos 6 caracteres.
<!-- /usuarios -->

<!-- usuarios: ADMIN -->
## Guía para RAYPAC

RAYPAC carga cada máquina que manda a reparar, la envía con su remito y, cuando vuelve, confirma que la recibió. También envía y pide repuestos a DML. ADMIN puede hacer todo esto con los mismos botones.

- **Cargar una máquina:** **Nuevo Ingreso RAYPAC**. Contacto y mail del cliente los ven solo RAYPAC y ADMIN; al mail del cliente le llega el número de ticket.
- **Enviarla a DML:** en el ingreso, **Freezar y Enviar a ST** con el remito. Para mandar varias juntas, en la lista de RAYPAC se tildan y se toca **Enviar seleccionadas**: se freezan todas con el mismo remito y sale un solo mail a DML. Si alguna ya estaba freezada, no se envía ninguna.
- **Recibir la máquina reparada:** **Confirmar recepción** en Entregadas o en la ficha, con la fecha y quién la recibió.
- **Corregir una ficha ya recibida:** RAYPAC la desbloquea con los últimos 4 dígitos del remito de salida (ADMIN también puede usar su contraseña).
- **Repuestos:** RAYPAC arma envíos (**Nuevo Envío de Repuestos**, después **Freezar y marcar como enviado**) y pedidos (**Pedidos** → **Nuevo pedido**, y **Confirmar recepción** cuando llegan).
- **Su contraseña:** RAYPAC es el único usuario que la puede cambiar solo (**Cambiar mi contraseña**).
<!-- /usuarios -->

<!-- usuarios: DML_ST -->
## Guía para el técnico de DML

### Recibir la máquina

1. Abrí la máquina desde la campanita o desde la sección **RAYPAC** → **Ver**.
2. Revisá que coincida con lo que llegó y tocá **Dar de Alta en DML**.

Si RAYPAC mandó varias máquinas con el mismo remito, cada una se da de alta por separado.

### Crear el ticket

1. En el mismo ingreso tocá **Ir a crear ticket** (o, en la lista de RAYPAC, **Crear Ticket**).
2. Elegí el **Técnico ST Responsable** (obligatorio) y la fecha de ingreso.
3. Marcá el estado de cada una de las 23 partes del equipo, en el orden de la ficha modelo (carcaza naranja, base negra, mango, botones, batería, motores, cuchilla, platinas, rueda de arrastre, etc.). Si el modelo es OTRA, todas arrancan en NO APLICA. En **Otros** podés escribir lo que no esté en la lista. Lo que marques acá queda en la ficha como **Estado de ticket**: es cómo llegó la máquina y después no se cambia.
4. Tocá **Crear Ticket**. El ticket toma el número de serie (por ejemplo, TK-ABC123) y le llega por mail al cliente, si RAYPAC cargó su mail.
5. Para pegar en la máquina, abrí el ticket y tocá **Imprimir Solapa/Etiqueta**.

Si falta un técnico, un modelo o una opción de mano de obra en los desplegables, pedile al administrador del sistema que la agregue.

### Crear y completar la ficha

1. Desde el ticket tocá **Crear Ficha DML**. La ficha se crea sin número (dice "N° de ficha sin asignar") y se abre directamente para editarla. El número se asigna al enviarla a RAYPAC.
2. Completá lo que vayas sabiendo y tocá **Guardar Cambios** cada vez:
   - **Estado de la Reparación** (ver "Estados de la reparación"). Cuando terminás de reparar, ponela en **REPARADA**: quiere decir que falta filmar el video.
   - **Diagnóstico de Reparación**, después de reparar (mínimo 10 caracteres).
   - Nº de ciclos, horas adicionales, mecanizado y **Mano de Obra**.
   - **Número de Remito de Salida**: el remito con el que la máquina vuelve a RAYPAC.
3. **Estado del equipo:** una fila por parte, con **Parte**, **Estado de ticket** (cómo llegó, no se edita), **Estado actual** (el que cargás vos) y **Repuesto**. Una parte que todavía no revisaste dejala en **— Sin revisar —**: se guarda como POR INSPECCIONAR. La columna Repuesto es solo para ver: tocá el repuesto para ver su código, su descripción y la cantidad.

### Cargar los repuestos de la ficha

En **Repuestos Utilizados**:

1. Escribí el código del repuesto.
2. En **Parte**, elegí a qué parte de la máquina va. Si no es de ninguna, elegí **Otros (no es de ninguna parte)**.
3. Poné la cantidad y tocá **Agregar**. Antes de agregarlo, la ficha se guarda sola.

- El repuesto se descuenta del stock de DML. Si no alcanza el stock, el sistema avisa: si tocás **Agregar de todas formas**, el repuesto queda EN FALTA y no se descuenta.
- Cuando llega el stock de un repuesto EN FALTA, tocá **Mover a Stock**: pasa a EN STOCK, se descuenta del depósito y sigue en su parte.
- El repuesto aparece en la fila de su parte, en Estado del equipo. Los de **Otros** no aparecen en ninguna parte: están en la lista de Repuestos Utilizados y en Repuestos colocados.
- Si cargaste un repuesto mal o en la parte equivocada, tocá **Eliminar** (vuelve al stock si se había descontado) y agregalo de nuevo.

### Devolver la máquina a RAYPAC

1. Filmá el video de la máquina funcionando.
2. Abrí la ficha y tocá **Enviar a RAYPAC**. MÁQUINA LISTA PARA RETIRAR no se elige a mano en el estado: la pone el sistema con este botón.
3. El sistema revisa que estén el remito de salida, el diagnóstico y el técnico, que haya al menos una parte revisada o un repuesto cargado, y que no quede ningún repuesto EN FALTA. Si falta algo, lo lista en rojo.
4. Si está todo, la ficha recibe su número (el siguiente al último asignado), pasa a MÁQUINA LISTA PARA RETIRAR, el ticket se cierra y al comercial le llega un mail.

Hasta que RAYPAC confirme la recepción, la ficha se puede seguir editando. Después queda cerrada y ya no la podés editar.

### PDF de la ficha

En la ficha, **Descargar PDF** baja el informe para imprimir o mandar. **Recibir PDF por mail** te lo manda a tu casilla. Mientras la ficha no tiene número, el archivo se llama con el ticket (FICHA\_TK-….pdf).

En el PDF, la tabla de partes tiene las mismas columnas que la ficha; en Repuesto va solo el código. La tabla **Repuestos colocados** tiene todos los repuestos con su cantidad, también los de Otros.

### Seguimiento del pago

En **Entregadas** cargás en cada ficha el N° de factura y si están pagos el trabajo a RAYPAC y al técnico (DEBE o PAGADO).

### Buscar fichas y estadísticas

- En **Fichas ST** podés buscar una ficha (por número, cliente o ticket) y bajar todas con **Descargar Excel**.
- En cada ficha, **Historial de Estados** muestra por qué estados pasó la máquina y cuándo.
- En **Estadísticas** se ve el uso de repuestos y las reparaciones.
<!-- /usuarios -->

<!-- usuarios: ADMIN -->
## Guía para el técnico de DML

El técnico recibe cada máquina, abre su ticket y su ficha, la repara y la devuelve a RAYPAC. ADMIN puede hacer todo esto con los mismos botones.

- **Recibir:** **Dar de Alta en DML** en el ingreso. Si RAYPAC mandó varias máquinas con el mismo remito, cada una se da de alta por separado.
- **Ticket:** **Crear Ticket**, con el técnico responsable y el estado de las 23 partes. Ese estado queda en la ficha como **Estado de ticket** y no se cambia.
- **Ficha:** **Crear Ficha DML** la crea sin número y la abre para editar. La tabla Estado del equipo tiene Parte | Estado de ticket | Estado actual | Repuesto.
- **Repuestos de la ficha:** al agregar cada repuesto se elige a qué parte va, u **Otros (no es de ninguna parte)**. Se ve en la columna Repuesto de esa parte (tocándolo, código, descripción y cantidad) y, en el PDF, solo el código. Uno en la parte equivocada se corrige con **Eliminar** y agregándolo de nuevo. **Mover a Stock** pasa un repuesto EN FALTA a EN STOCK cuando llega.
- **Devolver:** con el video filmado, **Enviar a RAYPAC**: revisa que esté todo, le da número a la ficha, cierra el ticket y avisa al comercial.
- **Pago:** en **Entregadas**, el técnico y ADMIN cargan la factura y si está pago (RAYPAC no ve estas columnas).
- Además maneja el stock, los envíos de RAYPAC y los pedidos, igual que Repuestos.
<!-- /usuarios -->

<!-- usuarios: DML_ST, DML_REPUESTOS -->
## Stock, envíos y pedidos de repuestos
<!-- /usuarios -->
<!-- usuarios: ADMIN -->
## Guía para Repuestos de DML (y stock del técnico)

Repuestos maneja el stock del depósito de DML: recibe lo que manda RAYPAC y prepara lo que RAYPAC pide. El técnico y ADMIN pueden hacer estas mismas tareas.
<!-- /usuarios -->

<!-- usuarios: DML_ST, DML_REPUESTOS -->
### Consultar y corregir el stock

- En **Stock** se ve cada repuesto con su cantidad. Los botones de arriba cambian entre el stock de DML y el de RAYPAC. Se puede buscar por código o descripción y bajar la lista con **Descargar Excel**.
- **Ubicación:** el lugar del repuesto en el depósito (por ejemplo, un estante). Se cambia directo en la lista.
- **+ Nuevo Repuesto** da de alta un código que no existe. **Editar** corrige la cantidad o los datos de uno.
- Cuando un repuesto baja a 2, a 1 o a 0 unidades, el sistema manda un mail de alerta. Sale una sola vez por nivel: si el stock se corrige y queda igual, no se repite.
<!-- /usuarios -->
<!-- usuarios: ADMIN -->
### Consultar y corregir el stock

- En **Stock** se ve cada repuesto con su cantidad. Los botones de arriba cambian entre el stock de DML y el de RAYPAC. Se puede buscar por código o descripción y bajar la lista con **Descargar Excel**.
- **Ubicación:** el lugar del repuesto en el depósito. Se cambia directo en la lista.
- **+ Nuevo Repuesto** da de alta un código que no existe. **Editar** corrige la cantidad o los datos de uno.
- Borrar un repuesto lo puede hacer solo ADMIN.
- Cuando un repuesto baja a 2, a 1 o a 0 unidades, el sistema manda un mail de alerta a los destinatarios de "Stock bajo". Sale una sola vez por nivel: si el stock se corrige y queda igual, no se repite.
<!-- /usuarios -->
<!-- usuarios: DML_REPUESTOS -->
- En **Fichas ST** y **Tickets** podés consultar las reparaciones, sin editarlas. Una ficha en **REPARADA** ya está reparada, pero todavía falta filmar el video antes de devolverla a RAYPAC.
- En la ficha, **Descargar PDF** baja el informe de la reparación y **Recibir PDF por mail** te lo manda a tu casilla.
- En **Estadísticas** se ve el uso de repuestos.
<!-- /usuarios -->

<!-- usuarios: DML_ST, DML_REPUESTOS -->
### Recibir un envío de repuestos de RAYPAC

1. Abrí el envío desde la campanita o desde **Envíos** → Repuestos enviados. Por defecto se ven solo los pendientes; el selector **Pendientes** / **Todos (con recibidos)** cambia la vista.
2. Compará lo que llegó con el remito y cargá la cantidad recibida de cada repuesto, si alguna no coincide.
3. Completá la **Ubicación** en el depósito de cada repuesto que llegó.
4. Tocá **Dar Ingreso en DML**. Lo recibido se suma al stock de DML.

### Preparar y enviar un pedido de RAYPAC

1. Abrí el pedido desde la campanita o desde **Pedidos** → **Ver**.
2. **Descargar PDF** baja la lista de lo pedido con la ubicación de cada repuesto, para armarlo en el depósito.
3. Opcional: tocá **Marcar en preparación** para que RAYPAC vea que ya se está armando.
4. Tocá **Enviar a RAYPAC**. Cargá el **Remito de DML** y, en **Se envía**, cuánto mandás de cada repuesto (la tabla muestra cuánto se pidió y cuánto hay).
5. Confirmá. Lo enviado se descuenta del stock de DML y a RAYPAC le llega el aviso.
<!-- /usuarios -->
<!-- usuarios: ADMIN -->
### Recibir un envío de repuestos de RAYPAC

1. Abrí el envío desde la campanita o desde **Envíos** → Repuestos enviados. DML ve por defecto solo los pendientes; el selector **Pendientes** / **Todos (con recibidos)** cambia la vista.
2. Cargá la cantidad recibida de cada repuesto si no coincide con el remito, y la **Ubicación** en el depósito.
3. Tocá **Dar Ingreso en DML**. Lo recibido se suma al stock de DML.

### Preparar y enviar un pedido de RAYPAC

1. Abrí el pedido. **Descargar PDF** baja la lista con la ubicación de cada repuesto.
2. Opcional: **Marcar en preparación**.
3. **Enviar a RAYPAC**, con el **Remito de DML** y cuánto se manda de cada repuesto. Lo enviado se descuenta del stock y a RAYPAC le llega el aviso.
<!-- /usuarios -->

<!-- usuarios: ADMIN -->
## Guía para ADMIN

ADMIN puede hacer todo lo de los otros usuarios y además maneja la configuración del sistema desde el menú **Admin** de la barra.

### Qué puede hacer cada usuario

ADMIN puede hacer todo lo de esta tabla.

| Sección | RAYPAC | Técnico | Repuestos |
| --- | --- | --- | --- |
| RAYPAC (ingresos) | Carga, edita y envía las máquinas (una o varias juntas) | Ve los ingresos y da de alta las máquinas en DML | — |
| Envíos de repuestos | Arma, edita y envía los envíos | Ve los envíos y les da ingreso en DML | Ve los envíos y les da ingreso en DML |
| Pedidos de repuestos | Pide, edita, cancela y confirma la recepción | Prepara y envía los pedidos | Prepara y envía los pedidos |
| Tickets | Ve los tickets | Crea los tickets e imprime la etiqueta | Ve los tickets |
| Fichas ST | Ve las fichas; desbloquea y corrige una ficha ya recibida | Crea y edita las fichas, carga repuestos, las envía a RAYPAC | Ve las fichas |
| Entregadas | Ve las fichas entregadas y confirma la recepción | Ve las entregadas y carga factura y pago | — |
| Stock | Ve el stock de DML y de RAYPAC | Ve, da de alta, edita y cambia la ubicación | Ve, da de alta, edita y cambia la ubicación |
| Estadísticas | Ve las estadísticas y baja los ingresos en Excel | Ve las estadísticas y baja las fichas en Excel | Ve las estadísticas |
| Su contraseña | La cambia él mismo | La cambia ADMIN | La cambia ADMIN |
| Menú Admin | — | — | — |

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
| Nuevo pedido o máquina ingresada | RAYPAC envía una máquina (o varias juntas, en un solo mail), un pedido o un envío de repuestos |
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
- **Desfreezar un envío de repuestos de RAYPAC:** en el envío, **Desfreezar** con los últimos 4 dígitos del remito. RAYPAC lo puede volver a editar.
- **Desbloquear una ficha ya recibida:** con los últimos 4 dígitos del remito de salida o con tu propia contraseña.
- **Borrar un repuesto del stock:** solo ADMIN, desde **Stock**.
- **Cargar stock desde la planilla:** reemplaza el stock de DML con la planilla del cliente. Lo que se haya movido en el sistema después de la fecha de la planilla se pierde, así que descargá un backup antes.
<!-- /usuarios -->

## Preguntas frecuentes

<!-- usuarios: RAYPAC, DML_ST, DML_REPUESTOS -->
- **No veo una sección o un botón.** Cada usuario ve solo lo suyo. Si te falta algo que necesitás, pedile al administrador del sistema que revise tu usuario.
- **"Demasiados intentos fallidos" al entrar.** Esperá 15 minutos y probá de nuevo. Si no recordás la contraseña, pedile al administrador del sistema una nueva.
<!-- /usuarios -->
<!-- usuarios: ADMIN -->
- **No veo una sección o un botón.** Cada usuario ve solo lo suyo. Si a alguien le falta algo que necesita, revisá su rol en Admin → Usuarios.
- **"Demasiados intentos fallidos" al entrar.** Esperá 15 minutos y probá de nuevo. Si alguien no recuerda la contraseña, ADMIN le pone una nueva.
<!-- /usuarios -->
- **"La página quedó vieja y no se guardó nada".** La página estuvo abierta mucho tiempo. Volvé a cargar los datos y guardá de nuevo.
<!-- usuarios: DML_ST -->
- **No puedo crear el ticket.** RAYPAC tiene que haber enviado la máquina y vos tenés que haberla dado de alta en DML.
- **No puedo enviar la ficha a RAYPAC.** Leé la lista en rojo: falta el remito de salida, el diagnóstico, el técnico, o hay un repuesto EN FALTA.
- **Cargué un repuesto en la parte equivocada.** Eliminalo y agregalo de nuevo eligiendo la parte correcta.
<!-- /usuarios -->
<!-- usuarios: ADMIN -->
- **No puedo crear el ticket.** El ingreso tiene que estar freezado por RAYPAC y dado de alta en DML.
- **No puedo enviar la ficha a RAYPAC.** Leé la lista en rojo: falta el remito de salida, el diagnóstico, el técnico, o hay un repuesto EN FALTA.
- **Un repuesto quedó en la parte equivocada.** Se elimina y se agrega de nuevo eligiendo la parte correcta.
- **RAYPAC se equivocó en un ingreso ya freezado.** ADMIN lo desfreeza con los últimos 4 dígitos del remito, se corrige y se vuelve a freezar.
- **Hay que corregir una ficha que RAYPAC ya recibió.** RAYPAC o ADMIN la desbloquean con los últimos 4 dígitos del remito de salida.
<!-- /usuarios -->
<!-- usuarios: RAYPAC -->
- **Me equivoqué en un ingreso ya freezado.** Pedile a DML que lo desfreeze: necesita los últimos 4 dígitos del remito. Corregilo y volvé a freezarlo.
- **No puedo enviar varias máquinas juntas.** Solo se pueden tildar las que todavía no se freezaron. Si una ya estaba freezada, sacala de la selección.
- **Hay que corregir una ficha que ya recibí.** Desbloqueala con los últimos 4 dígitos del remito de salida (ver "Corregir una ficha que ya recibiste").
- **El cliente quiere saber cómo va su máquina.** Al crear el ticket le llega un mail con su número de ticket. Con ese número consulta a su comercial, que ve el estado en el sistema.
<!-- /usuarios -->
<!-- usuarios: RAYPAC, DML_ST, DML_REPUESTOS -->
- **No me llega un mail del sistema.** Revisá la carpeta de spam. Si sigue sin llegar, pedile al administrador del sistema que revise los avisos por mail.
<!-- /usuarios -->
<!-- usuarios: ADMIN -->
- **No llega un mail del sistema.** Revisá la carpeta de spam. Si sigue sin llegar, revisá que ese aviso tenga el mail en Notificaciones por mail.
- **El cliente quiere saber cómo va su máquina.** Al crear el ticket le llega un mail con su número de ticket. Con ese número consulta a su comercial, que ve el estado en el sistema.
- **Un comercial, técnico, modelo o tipo de máquina nuevo no aparece en el desplegable.** ADMIN lo agrega en Admin → Listas.
<!-- /usuarios -->
