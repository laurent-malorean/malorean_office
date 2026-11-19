tmux new -s wiki        # ouvre une session nommée « wiki »
uv run wiki             # lancé dedans
Si le SSH coupe, le wiki continue de tourner. Pour retrouver ta session après t'être reconnecté :


tmux attach -t wiki

