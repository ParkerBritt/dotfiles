# Runs once fish is ready, to swap the saved prompt for the real one

# Go back to the top just before the first prompt is drawn, so it covers the saved one
function fish_right_prompt
    printf '\e[H' >/dev/tty
    functions -e fish_right_prompt
end

# Show the cursor again, prompt.py hides it
functions -c fish_prompt real_prompt
function fish_prompt
    real_prompt
    printf '\e[?25h'
end
