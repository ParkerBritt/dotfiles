set fish_greeting
source $__fish_config_dir/env_vars.fish

# User specific environment

if status is-interactive
    # Commands to run in interactive sessions can go here
    source $__fish_config_dir/aliases.fish
    source $__fish_config_dir/keybinds.fish

    # zellij
    set -gx ZELLIJ_AUTO_EXIT true
    $HOME/.config/zellij/scripts/install-plugins.sh
    eval (zellij setup --generate-auto-start fish | string collect)

    # Getting full starship init and skipping right prompt shave off a couple ms on startup
    starship init fish --print-full-init | source
    functions -e fish_right_prompt # Erase empty prompt function

    # rand-colorscript

    # source /usr/share/autojump/autojump.fish

    # start tmux if not in session
    # if not set -q TMUX
    # exec tmux
    # end

    # zoxide
    zoxide init fish | source
end

# >>> conda initialize >>>
# !! Contents within this block are managed by 'conda init' !!
# eval /usr/bin/conda "shell.fish" "hook" $argv | source
# <<< conda initialize <<<
