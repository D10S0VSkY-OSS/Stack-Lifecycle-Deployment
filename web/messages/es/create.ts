/** "Crear con Kiboop": plain words only, people here may not be technical. */
export const create = {
  title: "Crear con Kiboop",
  subtitle: "Cuenta con tus palabras qué necesitas. Kiboop lo prepara y tú decides si se crea.",
  how: "Así funciona",
  promise: "Nada se crea, se cambia ni se borra sin que una persona pulse el botón.",
  progress: "Progreso",
  official: "oficial",
  seeChange: "Ver el cambio guardado",
  openResult: "Ver lo que se ha creado",
  following: "Preparando: {what}. Sigue los pasos al lado.",
  steps: {
    understand: {
      now: "Entender lo que necesitas",
      done: "Entendido",
    },
    pieces: {
      now: "Elegir las piezas",
      done: "Piezas elegidas",
    },
    design: {
      now: "Revisar el diseño",
      done: "Diseño revisado",
    },
    save: {
      now: "Guardarlo en el repositorio",
      done: "Guardado en el repositorio",
    },
    plan: {
      now: "Calcular los cambios",
      done: "Cambios calculados",
    },
    approve: {
      now: "Tu decisión",
      done: "Aprobado",
    },
    create: {
      now: "Crearlo",
      done: "Creado y en marcha",
    },
  },
  states: {
    done: "hecho",
    running: "en curso",
    waiting: "te espera a ti",
    failed: "falló",
    todo: "pendiente",
  },
  review: {
    accountProject: "Vacío: el de la cuenta conectada",
    notOfficial:
      "Usa piezas de un repositorio propio, no oficiales. Échales un vistazo antes de seguir.",
    go: "Seguir",
    safe: "Esto solo lo guarda y calcula qué cambiaría. Todavía no crea nada.",
  },
  changes: {
    none: "No hay nada que cambiar",
    add: "{count, plural, one {Se creará # cosa} other {Se crearán # cosas}}",
    change: "{count, plural, one {cambiará #} other {cambiarán #}}",
    destroy: "{count, plural, one {se borrará #} other {se borrarán #}}",
    cost: "unos {amount} al mes",
    usage: "el coste depende del uso",
    noCost: "sin estimación de coste",
  },
  approve: {
    someoneElse: "Falta que lo apruebe alguien con permiso. En cuanto lo haga, seguirá desde aquí.",
    where:
      "Se creará «{name}» en {project}, entorno {environment}. Quedará registrado a tu nombre.",
    create: "Crear ahora",
    open: "Ver el despliegue",
  },
  failed: {
    run: "Este paso no ha terminado bien. No se ha perdido nada.",
    retry: "Reintentar",
    ask: "Que lo mire Kiboop",
    askPrompt:
      "El despliegue «{name}» ha fallado (tarea {task}). Dime la causa en una línea y propón la corrección.",
    askSavePrompt:
      "No se ha podido guardar la propuesta: «{reason}». Explícame qué pasa y cómo lo arreglo.",
  },
  details: {
    title: "Ver detalles técnicos",
  },
  repo: {
    missing: "Antes hay que elegir el repositorio donde se guardan los stacks nuevos.",
    label: "Repositorio para los stacks nuevos",
    save: "Guardar",
    hint: "Debe existir y tener al menos un commit. Necesita una integración con permiso de escritura:",
    integrations: "ver integraciones",
    askAdmin:
      "Pide a quien administra el workspace que elija el repositorio donde se guardan los stacks nuevos.",
    savedIn: "Se guarda en {repo}.",
    change: "Cambiar",
  },
  ideas: {
    files: {
      label: "Guardar ficheros",
      prompt: "Necesito un sitio seguro para guardar ficheros.",
    },
    network: {
      label: "Una red privada",
      prompt: "Necesito una red privada para mi equipo.",
    },
    database: {
      label: "Una base de datos",
      prompt: "Necesito una base de datos pequeña.",
    },
    web: {
      label: "Publicar una web",
      prompt: "Quiero publicar una aplicación web en contenedores.",
    },
  },
};
