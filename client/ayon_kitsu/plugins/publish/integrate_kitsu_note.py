# -*- coding: utf-8 -*-
import re

import gazu
import pyblish.api

from ayon_kitsu.pipeline import KitsuPublishContextPlugin


class IntegrateKitsuNote(KitsuPublishContextPlugin):
    """Integrate Kitsu Note"""

    order = pyblish.api.IntegratorOrder
    label = "Kitsu Note and Status"
    families = ["kitsu"]

    # status settings
    set_status_note = False
    note_status_shortname = "wfa"
    status_change_conditions = {
        "status_conditions": [],
        "family_requirements": [],
    }

    # comment settings
    custom_comment_template = {
        "enabled": False,
        "comment_template": "{comment}",
    }

    def format_publish_comment(self, instance):
        """Format the instance's publish comment

        Formats `instance.data` against the custom template.
        """

        def replace_missing_key(match):
            """If key is not found in kwargs, set None instead"""
            key = match.group(1)
            if key not in instance.data:
                self.log.warning(
                    "Key '{}' was not found in instance.data "
                    "and will be rendered as an empty string "
                    "in the comment".format(key)
                )
                return ""
            else:
                return str(instance.data[key])

        template = self.custom_comment_template["comment_template"]
        pattern = r"\{([^}]*)\}"
        return re.sub(pattern, replace_missing_key, template)

    def process(self, context):
        # Backwards compatibility for wront key
        if "product_type_requirements" in self.status_change_conditions:
            family_requirements = self.status_change_conditions[
                "product_type_requirements"
            ]
        else:
            family_requirements = self.status_change_conditions[
                "family_requirements"
            ]

        for instance in context:
            # Check if instance is a review by checking its family
            # Allow a match to primary family or any of families
            families = set(
                [instance.data["family"]] + instance.data.get("families", [])
            )
            if "review" not in families or "kitsu" not in families:
                continue

            kitsu_task = instance.data.get("kitsuTask")
            if not kitsu_task:
                continue

            # Get note status, by default uses the task status for the note
            # if it is not specified in the configuration
            shortname = kitsu_task["task_status"]["short_name"].upper()
            note_status = kitsu_task["task_status_id"]

            # Check if any status condition is not met
            allow_status_change = True
            for status_cond in (
                self.status_change_conditions["status_conditions"]
            ):
                condition = status_cond["condition"] == "equal"
                match = status_cond["short_name"].upper() == shortname
                if match and not condition or condition and not match:
                    allow_status_change = False
                    break

            # Check product type / family requirements (if any)
            if allow_status_change and family_requirements:
                # Collect published product types across the whole context.
                # Prefer `productType` (AYON naming) and fallback to `family`.
                published_types = set()
                for inst in context:
                    if not inst.data.get("publish"):
                        continue

                    pt = inst.data.get("productType") or inst.data.get("family")
                    if pt:
                        published_types.add(str(pt).lower())

                    # Include secondary families too (important for review instances
                    # where primary family is often "kitsu" and "review" is in "families")
                    for fam in (inst.data.get("families") or []):
                        if fam:
                            published_types.add(str(fam).lower())

                # Evaluate each requirement row as a membership rule:
                # - condition == "equal": required type must be present
                # - condition != "equal": required type must be absent
                for req in family_requirements:
                    cond_equal = req.get("condition") == "equal"
                    required = (
                        req.get("product_type")
                        or req.get("family")
                        or req.get("productType")
                        or ""
                    )
                    required = str(required).strip().lower()

                    if not required:
                        self.log.warning(
                            "Invalid family requirement (missing 'product_type'/'family'): %s",
                            req,
                        )
                        continue

                    present = required in published_types

                    if (cond_equal and not present) or ((not cond_equal) and present):
                        allow_status_change = False
                        break


            # Set note status
            if self.set_status_note and allow_status_change:
                kitsu_status = gazu.task.get_task_status_by_short_name(
                    self.note_status_shortname
                )
                if kitsu_status:
                    note_status = kitsu_status
                    self.log.info(f"Note Kitsu status: {note_status}")
                else:
                    self.log.info(
                        f"Cannot find {self.note_status_shortname} status."
                        " The status will not be changed!"
                    )

            # Get comment text body
            publish_comment = instance.data.get("comment")
            if self.custom_comment_template["enabled"]:
                publish_comment = self.format_publish_comment(instance)

            if not publish_comment:
                self.log.debug("Comment is not set.")
            else:
                self.log.debug(f"Comment is `{publish_comment}`")

            # Add comment to kitsu task
            self.log.debug(f'Add new note in tasks id {kitsu_task["id"]}')
            kitsu_comment = gazu.task.add_comment(
                kitsu_task, note_status, comment=publish_comment
            )

            instance.data["kitsuComment"] = kitsu_comment
