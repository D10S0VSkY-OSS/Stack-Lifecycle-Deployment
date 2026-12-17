/** Spanish copy of a new install's administrator and its guided first steps. */
export const setup = {
  title: "Crea tu administrador",
  intro: "Esta instalación es nueva. Esta cuenta será la dueña de todo; después podrás invitar a más personas.",
  username: "Usuario",
  usernameHelp: "De 3 a 12 letras, números, guion o guion bajo. Empieza por una letra.",
  password: "Contraseña",
  passwordHelp: "Al menos 8 caracteres, con una mayúscula, un número y un símbolo.",
  confirm: "Repite la contraseña",
  code: "Código de instalación",
  codeHelp: "Te lo da un comando en el servidor: mira «Primeros pasos» en la documentación.",
  submit: "Crear y entrar",
  creating: "Creando…",
  errors: {
    mismatch: "Las contraseñas no coinciden.",
    weak: "La contraseña no cumple los requisitos.",
    code: "El código de instalación no es correcto.",
    taken: "Ya existe un administrador. Inicia sesión.",
    failed: "No se ha podido crear. Revisa el usuario e inténtalo de nuevo.",
  },
};

export const firstSteps = {
  later: "Ir al panel",
  next: "Siguiente",
  done: "hecho",
  model: "Conectar mi asistente de IA",
  modelTitle: "Tu asistente de IA (opcional)",
  reminder: "{count, plural, one {Te queda # paso} other {Te quedan # pasos}} para tu primer despliegue.",
  continue: "Continuar",
  hide: "Ocultar",
  steps: {
    project: {
      label: "{Term}",
      title: "¡Hola! Soy tu Kiboop",
      text: "En cinco pasos desplegamos tu primer caso. Empieza por el nombre de lo que vas a construir.",
    },
    git: {
      label: "Git",
      title: "¿Dónde está tu código?",
      text: "Opcional. Hace falta para repositorios privados y para crear aplicaciones nuevas.",
    },
    cloud: {
      label: "Nube",
      title: "Conecta una nube",
      text: "Ahí se creará tu infraestructura. Las claves se cifran y nunca se vuelven a mostrar.",
    },
    stack: {
      label: "Stack",
      title: "Elige qué desplegar",
      text: "Empieza con uno listo para usar o trae tu propio repositorio.",
    },
    deploy: {
      label: "Desplegar",
      title: "Último paso: despliega",
      text: "Primero verás el plan con lo que se va a crear. Nada se crea hasta que lo apruebes.",
    },
  },
  git: {
    host: "Proveedor de Git",
    token: "Token de acceso",
    connect: "Conectar",
    skip: "Mi código es público, saltar",
    connected: "Git ya está conectado.",
    help: {
      github: "En GitHub: Settings → Developer settings → Tokens. Permisos: repo y workflow.",
      gitlab: "En GitLab: Preferences → Access tokens. Permiso: read_repository.",
    },
  },
  cloud: {
    skip: "Saltar por ahora",
  },
  stack: {
    use: "Usar este",
    own: "Mi propio repositorio",
    ownText: "Terraform, Helm y más, desde cualquier repositorio Git.",
    ownAction: "Traer mi repositorio",
  },
  deploy: {
    noStack: "Antes hace falta un stack.",
    pickStack: "Elegir un stack",
    action: "Desplegar",
  },
};
