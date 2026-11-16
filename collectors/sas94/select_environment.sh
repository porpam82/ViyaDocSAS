# Environment selector: POSIX shell, optional xterm-compatible mouse reporting.
# Sourced by collect_sas94.sh; no external UI package or Python is required.

environment_label() {
  case $1 in
    1) ENV_LABEL=Development;;
    2) ENV_LABEL=Test;;
    3) ENV_LABEL=Pre-Production;;
    4) ENV_LABEL=Production;;
    5) ENV_LABEL=Other;;
    *) return 1;;
  esac
}

environment_other() {
  while :; do
    prompt 'Nome do ambiente [Other]: '
    [ -n "$ANSWER" ] || ANSWER=Other
    if clean_text "$ANSWER"; then ENVIRONMENT=$ANSWER; return; fi
    say 'Indique um nome sem caracteres de controlo (até 4096 caracteres).'
  done
}

environment_number_menu() {
  section 'Escolher o ambiente'
  say 'Escolha um número e prima Enter. A escolha fica marcada com [x].'
  say ''
  for en_index in 1 2 3 4 5; do
    environment_label "$en_index"
    say "$en_index [ ] $ENV_LABEL"
  done
  say ''
  say '5 permite indicar outro nome. Também pode escrever a designação habitual.'
  while :; do
    prompt 'Ambiente (1-5 ou nome): '
    case $ANSWER in
      1|2|3|4|5)
        environment_label "$ANSWER"
        ENVIRONMENT=$ENV_LABEL
        [ "$ANSWER" != 5 ] || environment_other
        break;;
      ''|*[!0-9]*)
        if clean_text "$ANSWER"; then ENVIRONMENT=$ANSWER; break; fi;;
    esac
    say 'Escolha um número de 1 a 5 ou indique um nome de ambiente.'
  done
}

environment_menu_size() {
  set -- $(stty size 2>/dev/null)
  [ "$#" = 2 ] || return 1
  case $1:$2 in *[!0-9:]*) return 1;; esac
  ENV_MENU_ROWS=$1 ENV_MENU_COLUMNS=$2
  [ "$1" -ge $((${ENV_MENU_LINES:-15}+3)) ] && [ "$2" -ge 72 ]
}

environment_menu_same_size() {
  environment_menu_size && [ "$ENV_MENU_ROWS" = "$ENV_MENU_DRAW_ROWS" ] && [ "$ENV_MENU_COLUMNS" = "$ENV_MENU_DRAW_COLUMNS" ]
}

environment_mouse_available() {
  [ -t 0 ] && [ -t 2 ] && has stty || return 1
  case ${TERM:-} in
    xterm*|rxvt*|screen*|tmux*|putty*|alacritty*|wezterm*|foot*) ;;
    *) return 1;;
  esac
  environment_menu_size
}

environment_menu_restore() {
  if [ "$S94_MENU_ACTIVE" = yes ]; then
    # Stop mouse reporting before returning to prompts or password entry.
    printf '\033[?1000l\033[?1006l' >&2
    [ "${ENV_MENU_DRAWN:-no}" != yes ] || printf '\r\n' >&2
    S94_MENU_ACTIVE=no
  fi
  if [ -n "$TTY_STATE" ]; then
    stty "$TTY_STATE" 2>/dev/null || return 1
    TTY_STATE=
  fi
}

environment_menu_draw() {
  # The 15-line block stays in the normal scrollback. Redraw only these lines
  # relative to its last line, never clear the screen or switch buffers.
  if [ "$ENV_MENU_DRAWN" = yes ]; then printf '\033[14A\r' >&2; else printf '\r' >&2; fi
  em_help='Prima o numero correspondente para marcar [x].'
  [ "$ENV_MENU_MOUSE" != yes ] || em_help='Clique numa linha ou prima o numero correspondente para marcar [x].'
  printf '\033[2K%s\r\n\033[2K\r\n\033[2K%s\r\n\033[2K%s\r\n\033[2K\r\n' \
    '--- Escolher o ambiente ---' "$em_help" \
    'Setas: mover | Espaco ou x: marcar | Enter: confirmar' >&2
  for em_index in 1 2 3 4 5; do
    environment_label "$em_index"
    em_mark=' ' em_cursor=' '
    [ "$ENV_MENU_SELECTED" != "$em_index" ] || em_mark=x
    [ "$ENV_MENU_FOCUS" != "$em_index" ] || em_cursor='>'
    printf '\033[2K%s %s [%s] %s\r\n' "$em_cursor" "$em_index" "$em_mark" "$ENV_LABEL" >&2
  done
  printf '\033[2K\r\n\033[2K%s\r\n\033[2K%s\r\n\033[2K\r\n\033[2K%s\r' \
    '  [ Confirmar ]' '  0 Menu por numeros | q Sair' "$ENV_MENU_MESSAGE" >&2
  ENV_MENU_DRAWN=yes
}

environment_read_char() {
  if [ -n "${ENV_MENU_PENDING:-}" ]; then
    em_remaining=${ENV_MENU_PENDING#?}
    ENV_MENU_CHAR=${ENV_MENU_PENDING%"$em_remaining"}
    ENV_MENU_PENDING=$em_remaining
    return
  fi
  # The sentinel preserves Enter/newline in command substitution.
  em_read=$(dd bs=1 count=1 2>/dev/null; printf '.')
  ENV_MENU_CHAR=${em_read%.}
}

environment_cursor_position() {
  # Mouse coordinates are absolute screen rows. Ask for the current position,
  # then account for natural scrolling when the inline block reaches bottom.
  # If unsupported, keep the inline keyboard menu without enabling the mouse.
  ENV_MENU_MOUSE=no ENV_MENU_TOP=1 ENV_MENU_PENDING=
  em_probe= em_probe_count=0
  printf '\033[6n' >&2
  while [ "$em_probe_count" -lt 64 ]; do
    environment_read_char
    [ -n "$ENV_MENU_CHAR" ] || break
    em_probe=$em_probe$ENV_MENU_CHAR
    em_probe_count=$((em_probe_count+1))
    case $em_probe in *"$ENV_MENU_ESCAPE["*R) break;; esac
  done
  ENV_MENU_PENDING=$em_probe
  case $em_probe in
    *"$ENV_MENU_ESCAPE["*R)
      em_reply=${em_probe##*"$ENV_MENU_ESCAPE["}
      em_reply=${em_reply%R}
      case $em_reply in ''|*[!0-9\;]*) return 0;; esac
      em_row=${em_reply%%;*}; em_column=${em_reply#*;}
      [ "$em_reply" = "$em_row;$em_column" ] || return 0
      case $em_row:$em_column in *[!0-9:]*|0*|*:0*) return 0;; esac
      [ -n "$em_row" ] && [ -n "$em_column" ] || return 0
      [ "${#em_row}" -le 4 ] && [ "${#em_column}" -le 4 ] || return 0
      [ "$em_row" -le "$ENV_MENU_ROWS" ] && [ "$em_column" -le "$ENV_MENU_COLUMNS" ] || return 0
      ENV_MENU_PENDING=${em_probe%"$ENV_MENU_ESCAPE["*}
      ENV_MENU_TOP=$em_row
      [ "$ENV_MENU_TOP" -le $((ENV_MENU_ROWS-${ENV_MENU_LINES:-15}+1)) ] || ENV_MENU_TOP=$((ENV_MENU_ROWS-${ENV_MENU_LINES:-15}+1))
      ENV_MENU_MOUSE=yes;;
  esac
}

environment_read_key() {
  # Short timed reads let the parent shell handle Ctrl+C/termination even
  # while dd is waiting in a command substitution. Do not redraw on idle.
  while :; do
    environment_read_char
    [ -z "$ENV_MENU_CHAR" ] || break
    if ! environment_menu_same_size; then ENV_MENU_KEY=plain; return; fi
  done
  ENV_MENU_KEY=$ENV_MENU_CHAR
  [ "$ENV_MENU_CHAR" = "$ENV_MENU_ESCAPE" ] || return 0
  # An isolated Escape or a truncated packet must not block the terminal.
  stty min 0 time 1 || fail 'Não foi possível ler as teclas do menu.'
  ENV_MENU_SEQUENCE= em_count=0
  while [ "$em_count" -lt 40 ]; do
    environment_read_char
    [ -n "$ENV_MENU_CHAR" ] || break
    ENV_MENU_SEQUENCE=$ENV_MENU_SEQUENCE$ENV_MENU_CHAR
    em_count=$((em_count+1))
    case $ENV_MENU_CHAR in [A-Za-z~]) break;; esac
  done
  stty min 0 time 2 || fail 'Não foi possível restaurar a leitura do menu.'
  case $ENV_MENU_SEQUENCE in
    '') ENV_MENU_KEY=plain;;
    '[A') ENV_MENU_KEY=up;;
    '[B') ENV_MENU_KEY=down;;
    '[<'*M|'[<'*m) ENV_MENU_KEY=mouse;;
    *) ENV_MENU_KEY=ignore;;
  esac
}

environment_mouse_click() {
  [ "$ENV_MENU_MOUSE" = yes ] || return
  case $ENV_MENU_SEQUENCE in *M) em_action=press;; *m) em_action=release;; esac
  em_packet=${ENV_MENU_SEQUENCE#'[<'}
  em_packet=${em_packet%?}
  case $em_packet in ''|*[!0-9\;]*) return;; esac
  em_button=${em_packet%%;*}; em_tail=${em_packet#*;}
  em_column=${em_tail%%;*}; em_row=${em_tail#*;}
  # Only a left-button press with three bounded numeric fields is actionable.
  [ "$em_packet" = "$em_button;$em_column;$em_row" ] || return
  [ "$em_button" = 0 ] || return
  case $em_column:$em_row in *[!0-9:]*) return;; esac
  [ -n "$em_column" ] && [ -n "$em_row" ] || return
  [ "${#em_column}" -le 4 ] && [ "${#em_row}" -le 4 ] || return
  case $em_column:$em_row in 0*|*:0*) return;; esac
  em_row=$((em_row-ENV_MENU_TOP+1))
  if [ "$em_action" = release ]; then
    # Confirm on release, consuming the complete click before normal prompts.
    if [ "$ENV_MENU_CONFIRM_ARMED" = yes ] && [ "$em_row" = $((${ENV_MENU_CHOICES:-5}+7)) ] && [ "$em_column" -ge 3 ] && [ "$em_column" -le 15 ]; then
      ENV_MENU_KEY=confirm
    fi
    ENV_MENU_CONFIRM_ARMED=no
  elif [ "$em_row" -ge 6 ] && [ "$em_row" -le $((${ENV_MENU_CHOICES:-5}+5)) ] && [ "$em_column" -ge 3 ] && [ "$em_column" -le "${ENV_MENU_CLICK_COLUMNS:-30}" ]; then
    ENV_MENU_FOCUS=$((em_row-5))
    if [ "${ENV_MENU_KIND:-environment}" = tiers ]; then tiers_menu_toggle "$ENV_MENU_FOCUS"
    else ENV_MENU_SELECTED=$ENV_MENU_FOCUS; fi
    ENV_MENU_MESSAGE='Prima Enter ou clique em Confirmar para continuar.'
  elif [ "$em_row" = $((${ENV_MENU_CHOICES:-5}+7)) ] && [ "$em_column" -ge 3 ] && [ "$em_column" -le 15 ]; then
    ENV_MENU_CONFIRM_ARMED=yes
  fi
}

environment_mouse_menu() {
  TTY_STATE=$(stty -g) || return 1
  stty -echo -icanon isig icrnl min 0 time 2 || { environment_menu_restore || fail 'Não foi possível restaurar o terminal.'; return 1; }
  S94_MENU_ACTIVE=yes
  ENV_MENU_DRAWN=no ENV_MENU_PENDING=
  ENV_MENU_ESCAPE=$(printf '\033')
  ENV_MENU_EOT=$(printf '\004')
  ENV_MENU_SELECTED= ENV_MENU_FOCUS=1 ENV_MENU_CONFIRM_ARMED=no
  environment_menu_size || { environment_menu_restore; return 1; }
  ENV_MENU_DRAW_ROWS=$ENV_MENU_ROWS ENV_MENU_DRAW_COLUMNS=$ENV_MENU_COLUMNS
  printf '\n' >&2
  environment_cursor_position
  [ "$ENV_MENU_MOUSE" != yes ] || printf '\033[?1000h\033[?1006h' >&2
  ENV_MENU_MESSAGE='Selecione apenas um ambiente. Nenhum esta marcado ainda.'
  while :; do
    if ! environment_menu_same_size; then
      environment_menu_restore || fail 'Não foi possível restaurar o terminal.'
      return 1
    fi
    environment_menu_draw
    environment_read_key
    # A resize between drawing and a click makes its coordinates unreliable.
    if ! environment_menu_same_size; then
      environment_menu_restore || fail 'Não foi possível restaurar o terminal.'
      return 1
    fi
    case $ENV_MENU_KEY in
      mouse) environment_mouse_click;;
      1|2|3|4|5)
        ENV_MENU_SELECTED=$ENV_MENU_KEY; ENV_MENU_FOCUS=$ENV_MENU_KEY
        ENV_MENU_MESSAGE='Prima Enter ou clique em Confirmar para continuar.';;
      up) [ "$ENV_MENU_FOCUS" -le 1 ] || ENV_MENU_FOCUS=$((ENV_MENU_FOCUS-1));;
      down) [ "$ENV_MENU_FOCUS" -ge 5 ] || ENV_MENU_FOCUS=$((ENV_MENU_FOCUS+1));;
      ' '|x|X)
        ENV_MENU_SELECTED=$ENV_MENU_FOCUS
        ENV_MENU_MESSAGE='Prima Enter ou clique em Confirmar para continuar.';;
      "$NL") ENV_MENU_KEY=confirm;;
      0|plain)
        environment_menu_restore || fail 'Não foi possível restaurar o terminal.'
        return 1;;
      q|Q|"$ENV_MENU_EOT")
        environment_menu_restore || fail 'Não foi possível restaurar o terminal.'
        say 'Recolha cancelada na escolha do ambiente.'; exit 0;;
    esac
    if [ "$ENV_MENU_KEY" = confirm ]; then
      if [ -z "$ENV_MENU_SELECTED" ]; then
        ENV_MENU_MESSAGE='Escolha primeiro um ambiente (clique, numero ou x).'
        continue
      fi
      environment_label "$ENV_MENU_SELECTED"
      ENVIRONMENT=$ENV_LABEL
      environment_menu_restore || fail 'Não foi possível restaurar o terminal.'
      [ "$ENV_MENU_SELECTED" != 5 ] || environment_other
      return 0
    fi
  done
}

select_environment() {
  ENV_MENU_KIND=environment ENV_MENU_LINES=15 ENV_MENU_CHOICES=5 ENV_MENU_CLICK_COLUMNS=30
  if environment_mouse_available; then
    environment_mouse_menu || environment_number_menu
  else
    environment_number_menu
  fi
  say "Ambiente selecionado: [x] $ENVIRONMENT"
}
