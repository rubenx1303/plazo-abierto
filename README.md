# Plazo abierto

**Las oposiciones a las que todavía te puedes apuntar.** Cada mañana, este proyecto lee solo el Boletín Oficial del Estado (BOE), saca de cada convocatoria el puesto, las plazas, el sitio, los estudios que piden y el día en que se cierra el plazo, y publica la lista ordenada. Cada una explica dónde y cómo apuntarse. Se puede filtrar, descargar en Excel o llevar al calendario del móvil.

**[Abrir la web](https://rubenx1303.github.io/plazo-abierto/)**

![Portada](docs/img/portada.png)

## Qué resuelve

El BOE no publica una tabla de oposiciones: publica textos. Y casi nunca dice qué día termina el plazo, sino algo como «veinte días hábiles a contar desde el siguiente al de la publicación». Hay que leer cada anuncio y contar los días en un calendario.

Aquí ese trabajo está hecho para todo 2026:

| | |
|---|---|
| Anuncios leídos | 10.463, del 1 de enero al 26 de diciembre de 2026 |
| Convocatorias | 8.797: 6.639 de ayuntamientos, diputaciones y otras entidades locales, 1.271 del Estado, 715 de universidades y 172 autonómicas |
| Correcciones, ampliaciones y anulaciones leídas | 881 |
| Con el plazo abierto el 27 de diciembre | 664 |

![La lista](docs/img/lista.png)

## Cómo funciona

```mermaid
flowchart LR
    A[Sumario del BOE<br/>datos abiertos] --> B[Página de<br/>cada anuncio]
    B --> C{{Lectura:<br/>puesto, plazas, lugar,<br/>estudios y plazo}}
    F[(Festivos<br/>nacionales)] --> C
    C --> D[(datos/<br/>una línea por<br/>convocatoria)]
    D --> E{¿Pasa las<br/>comprobaciones?}
    E -->|sí| G[Web, Excel<br/>y calendarios]
    E -->|no| H[Se avisa y la web<br/>se queda como estaba]
```

Una acción de GitHub lo ejecuta de lunes a sábado, sin servidor ni base de datos. Cada pasada repasa los últimos diez días, porque hay suplementos y resúmenes que llegan tarde. Solo pide lo que falta, y repetirla no duplica nada. La portada dice cuántos puestos trajo el último BOE y deja ver solo esos, y quien se suscribe a un calendario recibe los plazos nuevos sin hacer nada. También aprende sola los festivos del año siguiente cuando el BOE publica el calendario oficial.

| Módulo | Qué hace |
|---|---|
| `boe.py` | Baja el sumario y los anuncios, despacio y respetando `robots.txt` |
| `pagina.py` | Separa la página del anuncio en título, párrafos y notas |
| `lectura.py` | Entiende el texto: plazas, puesto, turno, grupo, estudios y plazo |
| `calendario.py` | Cuenta días hábiles, naturales y meses, y aprende los festivos |
| `como.py` | Saca del anuncio dónde se presenta la solicitud, con qué impreso y si vale en papel |
| `sedes.py` | Encuentra la sede electrónica de cada ayuntamiento y la web de cada boletín |
| `lugares.py` | Averigua la provincia |
| `archivo.py` | Guarda las convocatorias y les aplica los cambios posteriores |
| `salida.py` | Escribe los datos de la web, el CSV y los 324 calendarios |

## Sobre las fechas

- **Es la más temprana posible.** Se descuentan sábados, domingos y festivos nacionales. Un festivo autonómico o local solo puede alargar el plazo.
- **Si no está claro, se dice.** Cuando el plazo cuenta desde otro boletín o el anuncio no lo aclara, la fila lo avisa. Si no se puede calcular, no se pone fecha.
- **Agosto.** Muchos ministerios y universidades lo declaran inhábil en una resolución aparte. Esas convocatorias llevan un aviso.
- **Ampliado solo para algunas plazas.** Mientras siga abierto el primer plazo se deja esa fecha, que es la prudente, y la fila lo avisa.

La lectura es automática y puede fallar. El único texto que vale es el del BOE, y cada fila lo enlaza.

## Dónde y cómo apuntarse

Depende de quién convoca, porque el BOE no lo cuenta igual en todos los casos:

- **Estado, universidades y comunidades.** Se lee del propio anuncio: la dirección donde se presenta, el impreso, si también vale un registro público o si solo se admite por internet. Si el anuncio no lo deja claro, la web lo dice y enlaza el BOE.
- **Ayuntamientos, diputaciones y cabildos.** El BOE no lo explica: solo nombra el boletín que publica las bases. La fila enlaza ese boletín, con su número y su fecha, y la sede electrónica de quien convoca.

Las sedes están en `datos/sedes.json`. Hay sede de 7.362 municipios; de otros 326 solo se encontró la web, y en ese caso la fila lo dice. De 459 no se pudo confirmar ninguna de las dos y sale sin enlace. El punto de partida fue la web de cada municipio en Wikidata; después se visitó cada una en busca de su sede y se comprobó que la página respondía y era de ese ayuntamiento. Así se apartaron dominios caducados que hoy son casas de apuestas. La lista es del 27 de diciembre de 2026 y no se renueva sola: si una dirección cambia, hay que corregirla ahí.

## Las rectificaciones del BOE

El BOE se corrige a sí mismo con anuncios del tipo «donde dice «Ayuntamiento de Zaragoza», debe decir «Ayuntamiento de María de Huerva»». Esos cambios se aplican sobre el texto original y se vuelve a leer: en 2026 cambian el ayuntamiento, las plazas, el puesto o el plazo de 85 convocatorias. Si el trozo corregido se repite en varias plazas y no se sabe cuál es, no se toca nada y la fila enlaza la corrección.

## Cómo se ha comprobado

- Un segundo programa, escrito aparte, volvió a leer las 6.639 convocatorias locales. En las 6.240 que usan la fórmula habitual para el plazo, **la fecha coincide en todas**. Las otras 399 usan otra redacción y se comprobaron aparte; las que cuentan desde otro boletín llevan fecha solo si el anuncio dice qué día salió en él. En plazas y puestos hubo 16 avisos; vistos uno a uno, el fallo era del segundo programa.
- Con las 2.158 del Estado, universidades y comunidades se hizo otra comprobación independiente de plazos, plazas y turnos. Sacó errores que las muestras no habían visto: 1.306 plazas de turno libre de la Agencia Tributaria figuraban como reservadas a funcionarios, siete convocatorias daban como plazo los dos días de otro trámite y unas veinte decían «sin plazo» teniéndolo. Están corregidos y cada caso tiene su prueba automática. Después de corregir, todas las fechas calculadas coinciden con el texto del BOE.
- Las 596 correcciones, ampliaciones y anulaciones que afectan a una convocatoria del archivo se contrastaron con su texto. Dieciséis ampliaban o reabrían el plazo con una redacción poco habitual («se amplía en cinco días hábiles») y no se estaban leyendo bien.
- Las 161 no locales que estaban abiertas se leyeron una a una junto al texto del BOE.
- 49 convocatorias se compararon con el buscador oficial de administracion.gob.es. En 31 la fecha es la misma. Las demás se revisaron una a una: la mayoría difiere por agosto, por los festivos de Madrid o por plazos que acaban en domingo, y en alguna el BOE no coincide con el buscador.
- 30 convocatorias abiertas, elegidas al azar, se leyeron junto al texto del BOE: puesto, plazas y turno coinciden.
- De las 503 convocatorias locales abiertas el 27 de diciembre, 470 enlazan la sede de quien convoca, 29 su web y 4 quedan sin enlace. Un programa visitó todas esas direcciones y las que no nombraban con claridad a quien convoca se revisaron una a una. En las 161 no locales se leyó la frase de la que sale cada dato: 94 dan la dirección exacta, 50 solo dicen parte y 17 no lo explican.
- El número de anuncios leídos se contrasta con un recuento aparte de los sumarios: 10.463 en los dos. Así se descubrió que cinco días del año el sumario llega con otra forma y se perdían 119 anuncios.
- Se simuló una actualización perdida de varios días: el resultado es idéntico al de leer el año entero. También el cambio de año, con las convocatorias de 2026 aún abiertas en enero de 2027.

## Lo que no está

- Las que solo salen en el boletín de una comunidad o de una provincia. Es el caso de la mayoría de sanidad y educación.
- Las bolsas de empleo.
- Las del Banco de España, ENAIRE y los puertos: salen en la sección V del BOE y aquí se lee la II.B.
- Los estudios, cuando el anuncio no los indica y no se pueden saber por la escala o la profesión.

## Ejecutarlo

Necesita [uv](https://docs.astral.sh/uv/). Fuera de Windows no usa ninguna biblioteca externa.

```bash
export PYTHONPATH=src              # en PowerShell: $env:PYTHONPATH = "src"
uv run python -m plazo             # lee lo que falte y prepara la web
uv run pytest
uv run python -m http.server -d web 8000
```

`--desde` y `--hasta` releen unas fechas, y `--sin-boe` solo rehace la web con lo guardado.

## Fuentes

- Basado en datos de la [Agencia Estatal Boletín Oficial del Estado](https://www.boe.es). Este proyecto no es oficial ni tiene relación con ella. Los datos se han seleccionado y transformado. No se guardan nombres de personas.
- Webs de los municipios: [Wikidata](https://www.wikidata.org), con licencia CC0.
- Letra: [Encode Sans](https://github.com/thundernixon/Encode-Sans), con licencia SIL Open Font License.
