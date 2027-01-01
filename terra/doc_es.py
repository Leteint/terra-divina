"""Documentación — español."""
PAGES = [
    ("Documentación",
     "Terra Divina es un juego de dioses. No das órdenes a tus fieles: moldeas la tierra para ellos, "
     "y ellos construyen, crecen y salen a conquistar. Tu poder, la fe, nace de su número.\n\n"
     "Elige un capítulo, o pasa las páginas con ← y → (o con los botones de abajo).",
     None),
    ("El objetivo del juego",
     "Cada pueblo empieza en su isla con un puñado de fieles. Haz desaparecer a los pueblos rivales: "
     "un pueblo sin moradas ni fieles queda eliminado, y gana el último que siga en pie.\n\n"
     "• Allana la tierra: en un gran terreno llano, tus fieles construyen moradas más grandes.\n"
     "• Cuantos más habitantes tengas, más fe ganas y más poderes puedes lanzar.\n"
     "• Las islas están separadas por el mar: eleva la tierra en el agua para tender un puente hacia el enemigo.\n"
     "• Una morada llena hace salir a la mitad de sus habitantes: van a construir más lejos "
     "o a atacar una morada enemiga cercana.\n\n"
     "La barra de arriba muestra la fuerza de cada pueblo: la suma, en todas sus moradas y todos sus "
     "fieles en camino, de los habitantes multiplicados por la fuerza de su morada.",
     None),
    ("Moldear la tierra",
     "El primer poder, siempre disponible, cuesta 1 punto de fe por vértice movido.\n\n"
     "• Elevar un vértice sube la tierra (en el mar, emerge).\n"
     "• Bajar un vértice la hunde (hasta ahogarla).\n\n"
     "Solo actúas en tu territorio: la zona alrededor de tus moradas y tus fieles, "
     "bordeada de puntos (tecla T para mostrarlo u ocultarlo). Las pendientes son suaves: "
     "un vértice nunca supera a sus vecinos en más de un nivel, la tierra lo sigue.\n\n"
     "Cuidado: una morada cuyo suelo deja de ser llano se derrumba, y sus habitantes salen.",
     None),
    ("Las moradas y la fuerza",
     "El tamaño de una morada depende del terreno llano y libre a su alrededor. Cuanto más grande, "
     "más fuertes son sus habitantes, pero más despacio nacen.\n\n"
     "• La fuerza de una morada = sus habitantes × la fuerza de un habitante.\n"
     "• Un grupo de fieles más fuerte que una morada enemiga la toma; si no, la debilita.\n"
     "• Una morada que crece absorbe las pequeñas moradas de su bando que le estorban.\n"
     "• Casas y mansiones ocupan 2×2 casillas, el castillo 3×3.",
     "demeures"),
    ("Los fieles",
     "Los fieles que salen de una morada forman grupos: su fuerza es la de los habitantes que los "
     "componen. Según su fuerza, se ven como vagabundos, campesinos, milicianos, caballeros o príncipes.\n\n"
     "• Fuera de una morada, un fiel se desgasta: su barrita de vida se vacía en 80 segundos.\n"
     "• No se deja morir: casi agotado, si no puede construir, entra en una morada "
     "de su bando que tenga sitio.\n"
     "• Si cae al agua, nada hacia la orilla, pero su vida se agota en 5 segundos.\n"
     "• Dos grupos enemigos que se cruzan luchan en duelo: cada golpe cuesta a los dos, "
     "y el más fuerte conserva más o menos la diferencia.\n"
     "• Un grupo muy fuerte (más de 120) ya no construye: sale a conquistar.",
     None),
    ("Los poderes (1 a 4)",
     "Cada poder tiene un precio fijo en fe. La fe viene de tus habitantes, un poco cada segundo.\n\n"
     "• Moldear (1 por vértice): elevar, bajar.\n"
     "• Terremoto (150): la tierra tiembla alrededor del punto; las moradas que ya no están en llano se derrumban.\n"
     "• Llamada a las armas (40): clavas una bandera durante 30 segundos; tus fieles en camino se reúnen allí, "
     "se fusionan y atacan las moradas enemigas cercanas.\n"
     "• Pantano (90): en terreno llano, incluso en tierra enemiga. Se traga las moradas de la zona, "
     "y luego cada casilla de pantano se traga un grupo de fieles y se cierra.",
     "pouvoirs_a"),
    ("Los poderes (5 a 8)",
     "• Montaña (200): surge una montaña alrededor del punto, incluso fuera de tu territorio; "
     "todo lo que era llano queda trastocado.\n"
     "• Caballero (120): ver la página siguiente.\n"
     "• Diluvio (450): suben las aguas, todo el relieve baja un nivel, para todos. "
     "Los pueblos que viven bajo son los que más pierden.\n"
     "• Armagedón (800): la batalla final, ver más adelante.\n\n"
     "Con el teclado, elige un poder con las cifras 1 a 8, apunta con el cursor y lánzalo con Intro. "
     "Con el ratón o el dedo, toca su botón abajo y luego el lugar elegido.",
     "pouvoirs_b"),
    ("El caballero",
     "Lanza el hechizo en tu territorio: coloca un punto de reunión durante 45 segundos como máximo.\n\n"
     "• Mientras dura, tus fieles en camino acuden y se unen en un solo caballero, "
     "cada vez más fuerte.\n"
     "• Vuelve a lanzar el hechizo (es gratis) para terminar la reunión: el caballero sale entonces "
     "al ataque del enemigo. El botón del hechizo muestra el tiempo que queda.\n"
     "• El caballero no toma las moradas: las arrasa, una tras otra, mientras sea más fuerte "
     "que ellas. Busca un camino a pie: sin puente, espera.\n"
     "• No se desgasta. Si cae, se te avisa.",
     None),
    ("El Armagedón",
     "El poder más caro (800) pone fin a la partida.\n\n"
     "• Estalla al instante en el centro del mapa: una arena surge del mar, unida a cada isla por una calzada.\n"
     "• Todas las moradas se vacían: todos los habitantes de todos los pueblos marchan a la arena y luchan allí.\n"
     "• Ya nadie puede lanzar poderes, ni siquiera moldear la tierra.\n"
     "• Allí se corre y se golpea tres veces más rápido. Un fiel sin camino hasta la arena "
     "se agota en pocos segundos.\n"
     "• Al cabo de 30 segundos como mucho, gana el pueblo (o el equipo) más fuerte.\n\n"
     "Cuenta la fuerza total, no la fe: lánzalo cuando tu pueblo sea claramente más fuerte.",
     None),
    ("Varios pueblos, equipos",
     "Se juega de 2 a 4 pueblos: azules, rojos, verdes y amarillos. Con 2, dos islas frente a frente; "
     "con 3 o 4, cuatro islas (con 3, una queda libre).\n\n"
     "• Cada uno por su cuenta: un pueblo eliminado mira el resto, gana el último en pie.\n"
     "• Dos contra dos (con 4): los azules y los verdes, en las dos islas del mismo lado, contra los rojos "
     "y los amarillos. Los aliados no luchan entre sí ni se toman las moradas; su caballero "
     "y el Armagedón solo apuntan al equipo rival.\n"
     "• Los hechizos de terreno (terremoto, diluvio, montaña) afectan a todos: ¡no ahogues a tu aliado!\n"
     "• Un equipo gana cuando el otro ha desaparecido, aunque uno de sus pueblos haya caído por el camino.\n\n"
     "Contra el ordenador, elige 1, 2 o 3 rivales, o «Equipos»: los verdes son entonces tus aliados.",
     None),
    ("Jugar en red local",
     "PC y teléfonos Android juegan juntos en la misma red (el mismo router o la misma Wi-Fi), "
     "sin Internet.\n\n"
     "• Crear: juegas con los azules; los otros dispositivos eligen «Unirse a una partida» "
     "y la partida aparece sola (si no, escribe la dirección que muestra el anfitrión).\n"
     "• Servidor: un PC hace funcionar la partida sin jugar, por ejemplo para varios teléfonos.\n"
     "• Elige primero el número de pueblos. La partida empieza cuando todas las plazas están ocupadas, "
     "o antes con «Empezar la partida ahora»: el ordenador ocupa las plazas libres.\n"
     "• Si un jugador se va, el ordenador ocupa su lugar.\n"
     "• Todos los dispositivos deben tener la misma versión del juego. Cada uno conserva su idioma.",
     None),
    ("Los controles",
     "Ratón: clic izquierdo para elevar, clic derecho para bajar, rueda para el zoom; la vista se desplaza "
     "cuando el ratón toca el borde de la pantalla. Teléfono: un dedo aplica la herramienta elegida abajo "
     "(mantener «Elevar» quita tierra), deslizar mueve la vista, dos dedos hacen zoom.\n\n"
     "Tus teclas (se cambian en Ajustes → Teclas):",
     "touches"),
    ("Consejos",
     "• Al principio, allana alrededor de tus primeras tiendas: chozas, y luego casas, se llenan antes.\n"
     "• Guarda algo de fe: un terremoto bien colocado sobre las grandes moradas enemigas vale más "
     "que diez pequeños retoques.\n"
     "• Un puente estrecho se defiende bien: el caballero y las banderas tienen que pasar por él.\n"
     "• El pantano es temible en un terreno llano muy poblado, pero no dura.\n"
     "• No lances el Armagedón para salir de un apuro: gana el más fuerte.\n"
     "• ¿El juego va demasiado rápido? Ajustes → Ritmo de la partida: nacimientos más lentos, o todo el juego más lento.\n"
     "• F1 en la partida: el resumen de los controles. Esc: el menú.",
     None),
]
