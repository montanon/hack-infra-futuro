# Cómo participa un ciudadano en la evaluación ambiental (PAC)

Mapeo del recorrido que hace una persona para opinar sobre un proyecto en el Sistema de
Evaluación de Impacto Ambiental (SEIA), desde que llega al sitio del SEA hasta que presenta
su observación.

- **Fuentes**: páginas públicas de www.sea.gob.cl y seia.sea.gob.cl, revisadas el 2026-12-05.
  Plazos y reglas: `.agents/skills/corpus/seia/participation.md` (Ley 19.300 y DS 40/2012,
  confianza `official`).
- **Hasta dónde llegamos**: hasta el paso 1 del formulario de observación. Desde ahí se
  necesita la Clave Única de una persona real y una firma electrónica, así que no avanzamos.
- **Capturas**: tomadas en Chrome el 2026-12-05. Los nombres de personas (usuaria, representante legal, funcionaria del SEA) están ocultos o difuminados.

## El recorrido en una mirada

```mermaid
flowchart TD
    inicio["Ciudadano se entera de un proyecto"] --> tipo{"¿Es EIA o DIA?"}
    tipo -- "EIA" --> eia["PAC se abre sola: 60 días hábiles"]
    tipo -- "DIA" --> listaDia["Lista de DIA para solicitar PAC"]
    listaDia --> pedir["Pedir PAC: 2 organizaciones o 10 personas afectadas, 30 días hábiles"]
    pedir --> ordena{"¿El SEA la ordena?"}
    ordena -- "Sí" --> dia["PAC de 20 días hábiles"]
    ordena -- "No" --> sinPac["Sin PAC"]
    eia --> enPac["Proyectos en PAC"]
    dia --> enPac
    enPac --> ficha["Ver ficha del proyecto"]
    enPac --> calendario["Ver calendario: casa abierta, taller, reunión"]
    enPac --> presentar["Presentar observación"]
    presentar --> paso1["Paso 1: persona natural, apoderado o persona jurídica"]
    paso1 --> clave["Clave Única"]
    clave --> paso2["Paso 2: formulario, con anexos si no cabe"]
    paso2 --> paso3["Paso 3: firmar con Firma Electrónica Clave Única"]
    paso3 --> rca["El SEA responde en la RCA, publicada al menos 5 días antes de decidir"]
    rca --> considerada{"¿Se consideró la observación?"}
    considerada -- "No" --> reclamo["Reclamación, art. 20 Ley 19.300"]
```

## Paso a paso

### 1. Llegar al portal de participación
**Dónde**: https://www.sea.gob.cl/portal-de-participacion-ciudadana-y-consulta-indigena

Es la puerta de entrada. Ofrece ocho caminos:
- Aprende a realizar una observación ciudadana
- Realiza observaciones ciudadanas en proyectos con PAC en proceso
- Solicita inicio de PAC en Declaraciones de Impacto Ambiental (DIA)
- Calendario de próximas reuniones de PAC
- Revisa los proyectos calificados que tuvieron PAC
- Revisa los proyectos con PAC finalizada
- Conoce las estadísticas de PAC
- Capacitaciones

![00-portal-pac-inicio](capturas/00-portal-pac-inicio.jpg)
![01-portal-pac](capturas/01-portal-pac.jpg)

### 2. Aprender cómo se hace (opcional)
**Dónde**: `.../aprende-realizar-una-observacion-ciudadana`

El SEA define la PAC como el proceso para que la ciudadanía "pueda formular observaciones de
manera informada, teniendo el derecho a una respuesta fundada". Ofrece cuatro recursos:
1. Un video sobre el perfil ciudadano en e-SEIA.
2. Un curso en línea (https://seacapacita.sea.gob.cl, requiere crear cuenta).
3. Un video sobre cómo usar la Clave Única.
4. Capacitaciones en vivo por Teams, los últimos martes de cada mes entre marzo y noviembre.

**Ojo**: el enlace al calendario de capacitaciones dice "2023", así que está desactualizado.

![02-aprende-observacion](capturas/02-aprende-observacion.jpg)

### 3. Ver qué proyectos aceptan observaciones hoy
**Dónde**: https://seia.sea.gob.cl/externos/proyectos_en_pac.php (no pide iniciar sesión)

Es una lista de tarjetas. Cada una muestra el tipo (EIA o DIA), el estado, el nombre, la
región, el titular, la inversión, la fecha de presentación y las fechas de inicio y término
de la participación. Cada tarjeta tiene tres botones: **Ver Proyecto**, **Ver Calendario** y
**Presentar Observación**.

La página advierte que, si hay problemas para ingresar la observación, hay que escribir a
https://contacto.sea.gob.cl, y que se pueden adjuntar archivos si el texto no cabe.

El 2026-12-05 había 12 proyectos con PAC abierta. Por ejemplo, una extracción de áridos en
La Araucanía, abierta del 04/12/2026 al 06/01/2027.

![06-proyectos-en-pac](capturas/06-proyectos-en-pac.jpg)

### 4. Ir a las actividades presenciales (opcional)
**Dónde**: https://seia.sea.gob.cl/busqueda/buscadorParticipacionCiudadana.php

Un buscador por proyecto y región. Hay tres tipos de actividad: **casa abierta**, **taller de
apresto y diálogo** y **reunión** (más el "encuentro ciudadanía-titular"). Cada una tiene
fecha, hora, región y un botón "Ver Actividad". Una leyenda distingue las de hoy, las
próximas, las suspendidas y las finalizadas.

Dentro de un proyecto, el botón "Ver Calendario" puede mostrar "Sin actividades de
participación ciudadana", aunque la PAC esté abierta.

![05-calendario-reuniones](capturas/05-calendario-reuniones.jpg)
![07-actividades-pac](capturas/07-actividades-pac.jpg)

### 5. Presentar la observación (3 pasos)
**Dónde**: botón "Presentar Observación" →
`https://seia.sea.gob.cl/pacDia/publico/solicitarPacDia.php?id_expediente=<id>`

Arriba aparece la ficha del proyecto (titular, tipología, región y encargado del SEA) y el
plazo exacto, por ejemplo: "Puedes presentar tu observación ciudadana hasta el 6 de enero de
2027, a las 23:59 horas".

Los pasos son: **1 Identificación → 2 Formulario → 3 Firmar documento**.

En el paso 1 hay que elegir cómo se participa. Las tres opciones usan Clave Única "sin
necesidad de registro":
- **Persona natural**
- **Apoderado/a o grupo de personas**
- **Persona jurídica** (organización o empresa)

Al elegir una opción aparece una ventana de "Confirmación de ingreso" con el nombre del
proyecto y los botones "No, volver" y "Sí, continuar". El texto de la página indica además: "Para
que su observación ciudadana se entienda por presentada, debe ser firmada con Firma
Electrónica Clave Única (FECU)". No pasamos de esta ventana.

**Con sesión iniciada** en e-SEIA, la lista de proyectos en PAC se ve como tabla (no como
tarjetas) y aparece el nombre de la persona en la barra superior.

![08-presentar-observacion-paso1](capturas/08-presentar-observacion-paso1.jpg)
![09-confirmacion-ingreso](capturas/09-confirmacion-ingreso.jpg)

### 6. Otras vías para presentarla
- **En papel**: en la oficina de partes del SEA de la región.
- **App SEA móvil**: solo para personas naturales.

En todos los casos, la observación debe tener fundamentos, referirse a la evaluación ambiental
del proyecto y ser legible y clara.

![03-realiza-observaciones](capturas/03-realiza-observaciones.jpg)

### 7. Si el proyecto es una DIA: pedir que se abra la PAC
**Dónde**: https://seia.sea.gob.cl/pacDia/publico/index.php

En las DIA la participación no se abre sola, hay que pedirla. Pueden pedirla al menos **2
organizaciones con personalidad jurídica** o al menos **10 personas naturales directamente
afectadas**, dentro de **30 días hábiles** desde que el listado mensual de DIA se publica en el
Diario Oficial. La lista muestra, para cada proyecto, las fechas de inicio y término para
solicitar y si el plazo está "Abierto".

Por ley, la PAC en una DIA solo procede si el proyecto genera **cargas ambientales**. Las
páginas del SEA lo explican de forma distinta (ver el corpus).

![04-solicita-pac-dia](capturas/04-solicita-pac-dia.jpg)
![10-dia-solicitar-pac](capturas/10-dia-solicitar-pac.jpg)

### 8. Después: la respuesta
El SEA responde cada observación en la Resolución de Calificación Ambiental (RCA), que se
publica al menos 5 días antes de la decisión. Si la observación no se consideró, se puede
presentar una reclamación (art. 20 de la Ley 19.300). Los proyectos ya calificados se revisan
en "Revisa los proyectos calificados que tuvieron PAC".

## Plazos clave

| | EIA | DIA |
|---|---|---|
| ¿Se abre sola? | Sí | No, hay que pedirla |
| Plazo para pedirla | — | 30 días hábiles |
| Duración de la PAC | 60 días hábiles | 20 días hábiles (10 si tiene certificación de conformidad) |
| Nueva ronda si la Adenda cambia el proyecto | 30 días hábiles | 10 días hábiles (+5) |

## Fricciones que vimos (ideas para el proyecto)

1. **Muchas puertas**: el portal (sea.gob.cl) y el sistema (seia.sea.gob.cl) son dos sitios con
   diseños distintos, y la misma información aparece en varios lugares.
2. **Hay que saber si es EIA o DIA**: el camino cambia por completo, pero eso no se explica
   donde la persona llega.
3. **Plazos en días hábiles**: cuesta calcular cuánto tiempo queda. La página de observación
   muestra la fecha límite exacta, pero las listas no.
4. **Clave Única y firma electrónica son obligatorias por internet**: es una barrera para
   personas sin Clave Única activa.
5. **Información vieja**: el calendario de capacitaciones enlazado es de 2023.
6. **Calendario vacío**: "Ver Calendario" puede no mostrar actividades aunque la PAC esté
   abierta.
7. **Para pedir PAC en una DIA hay que organizarse**: se necesitan 10 personas o 2
   organizaciones, y no hay ninguna herramienta para juntarlas.

## Capturas

Todas están en `capturas/` (JPG, 1366 px de ancho). Las tomamos desde un Chrome normal,
porque el firewall del SEA bloquea los navegadores automáticos ("Web Page Blocked!").

| Archivo | Página |
|---|---|
| `00-portal-pac-inicio.jpg` | Portal de participación, encabezado |
| `01-portal-pac.jpg` | Portal: "Solicita inicio de PAC" y "Realiza observaciones" |
| `02-aprende-observacion.jpg` | Aprende a realizar una observación |
| `03-realiza-observaciones.jpg` | Realiza observaciones (vías papel, web y app) |
| `04-solicita-pac-dia.jpg` | Solicita PAC en DIA (requisitos) |
| `05-calendario-reuniones.jpg` | Calendario de reuniones (portal) |
| `06-proyectos-en-pac.jpg` | Lista de proyectos en PAC (e-SEIA, con sesión) |
| `07-actividades-pac.jpg` | Buscador de actividades de PAC (tarjetas) |
| `08-presentar-observacion-paso1.jpg` | Presentar observación, paso 1 (nombres difuminados) |
| `09-confirmacion-ingreso.jpg` | Ventana "Confirmación de ingreso" (proyecto difuminado) |
| `10-dia-solicitar-pac.jpg` | Lista de DIA para solicitar PAC |

Pendiente: el paso 2 (formulario) y el paso 3 (firma). Requieren seguir con la Clave Única de
una persona real; no los abrimos para no iniciar una observación oficial.
