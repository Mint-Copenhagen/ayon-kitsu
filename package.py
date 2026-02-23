name = "kitsu"
title = "Kitsu"
<<<<<<< Updated upstream
version = "1.2.6+dev"
=======
version = "1.2.6-hotfix.3"
>>>>>>> Stashed changes
client_dir = "ayon_kitsu"

services = {
    "processor": {"image": f"ynput/ayon-kitsu-processor:{version}"},
}

ayon_required_addons = {
    "core": ">=0.3.0",
}
ayon_compatible_addons = {}
