from typing import Dict, Any, List

class EligibilityEngine:
    """
    Deterministic rule-based eligibility evaluation engine.
    Evaluates citizen profile against verified scheme rules.
    Outputs: MATCHED, NOT_MATCHED, UNKNOWN.
    """

    def evaluate(
        self,
        user_profile: Dict[str, Any],
        scheme_rules: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Evaluates user profile against structured scheme rules.
        Returns:
            {
                "status": "MATCHED" | "NOT_MATCHED" | "UNKNOWN",
                "matched_criteria": List[str],
                "unmatched_criteria": List[str],
                "missing_criteria": List[str]
            }
        """
        if not scheme_rules:
            return {
                "status": "UNKNOWN",
                "matched_criteria": [],
                "unmatched_criteria": [],
                "missing_criteria": ["No structured eligibility rules found for this scheme."]
            }

        matched = []
        unmatched = []
        missing = []

        # 1. Occupation Rule
        if "occupation" in scheme_rules:
            required_occs = [o.lower() for o in scheme_rules["occupation"]]
            user_occ = user_profile.get("occupation")
            if not user_occ:
                missing.append("Occupation / profession (e.g. Farmer, Student, Artisan)")
            elif user_occ.lower() in required_occs:
                matched.append(f"Occupation matches: {user_occ.title()}")
            else:
                unmatched.append(f"Occupation restriction: Required {', '.join(required_occs).title()}, provided {user_occ.title()}")

        # 2. Land ownership and any land-area limit are separate conditions.
        requires_land = scheme_rules.get("land_holding_required") is True
        has_land = user_profile.get("has_land")
        max_land = scheme_rules.get("max_land_holding_hectares")

        if requires_land:
            if has_land is None:
                missing.append("Land ownership status")
            elif has_land is False:
                unmatched.append("Cultivable land ownership required for this scheme")
            elif has_land is True:
                matched.append("Land ownership requirement satisfied")
            else:
                missing.append("Land ownership status")

        if max_land is not None and (not requires_land or has_land is not False):
            user_land = user_profile.get("land_holding_hectares")
            if user_land is None or user_land == "":
                missing.append("Land holding area in hectares")
            elif user_land > max_land:
                unmatched.append(f"Land holding exceeds maximum limit of {max_land} hectares (Provided: {user_land} ha)")
            else:
                matched.append(f"Land holding area is within the maximum limit of {max_land} hectares")

        # 3. Income Limit Rule
        if "max_family_income" in scheme_rules or "max_income" in scheme_rules:
            max_inc = scheme_rules.get("max_family_income")
            if max_inc is None:
                max_inc = scheme_rules.get("max_income")
            user_inc = user_profile.get("income")
            if user_inc is None:
                user_inc = user_profile.get("annual_income")

            if user_inc is None or user_inc == "":
                missing.append("Annual family income (in ₹)")
            elif user_inc <= max_inc:
                matched.append(f"Annual family income within limit (₹{user_inc:,} <= ₹{max_inc:,})")
            else:
                unmatched.append(f"Annual family income exceeds maximum eligible limit of ₹{max_inc:,} (Provided: ₹{user_inc:,})")

        # 4. State Restriction Rule
        state_constraints = []
        for rule_key in ("state", "states_allowed"):
            if rule_key not in scheme_rules:
                continue
            allowed = scheme_rules[rule_key]
            if isinstance(allowed, str):
                allowed_values = [allowed]
            elif isinstance(allowed, list):
                allowed_values = allowed
            else:
                continue

            normalized_allowed = {
                str(value).strip().casefold()
                for value in allowed_values
                if value is not None and str(value).strip()
            }
            if not normalized_allowed or "all" in normalized_allowed or "all india" in normalized_allowed:
                continue
            state_constraints.append(normalized_allowed)

        if state_constraints:
            user_state = user_profile.get("state")
            normalized_user_state = (
                str(user_state).strip().casefold()
                if user_state is not None
                else ""
            )
            if normalized_user_state in ("", "all", "all india", "other", "other state", "unknown"):
                missing.append("State of residence")
            elif all(normalized_user_state in allowed for allowed in state_constraints):
                matched.append(f"State matches: {str(user_state).strip().title()}")
            else:
                unmatched.append(
                    f"State restriction: {str(user_state).strip()} does not match the scheme's allowed state requirements"
                )

        # 5. Gender Requirement Rule
        if "gender" in scheme_rules:
            raw_g = scheme_rules["gender"]
            allowed_genders = [raw_g.lower()] if isinstance(raw_g, str) else [g.lower() for g in raw_g]
            user_gender = user_profile.get("gender")

            if not user_gender:
                missing.append("Gender")
            elif user_gender.lower() in allowed_genders:
                matched.append(f"Gender criteria satisfied ({user_gender.title()})")
            else:
                unmatched.append(f"Gender restriction: Scheme is for {', '.join(allowed_genders).title()}")

        # 5b. Head of Family Requirement Rule
        if scheme_rules.get("must_be_head_of_family"):
            is_head = user_profile.get("must_be_head_of_family")
            if is_head is None:
                is_head = user_profile.get("is_head_of_family")
            if is_head is None:
                missing.append("Head of family status on ration card")
            elif is_head is True:
                matched.append("Head of family condition satisfied")
            else:
                unmatched.append("Must be registered as female head of family on ration card")

        # 6. Notified Crop Requirement
        if scheme_rules.get("notified_crop_required"):
            has_notified_crop = user_profile.get("has_notified_crop")
            if has_notified_crop is None:
                missing.append("Whether your crop is notified for this scheme")
            elif has_notified_crop is True:
                matched.append("Crop is notified for this scheme")
            elif has_notified_crop is False:
                unmatched.append("A crop notified for this scheme is required")
            else:
                missing.append("Whether your crop is notified for this scheme")

        # 7. Education Status Requirement
        if "education_status" in scheme_rules:
            allowed_statuses = scheme_rules["education_status"]
            if isinstance(allowed_statuses, str):
                allowed_statuses = [allowed_statuses]
            elif not isinstance(allowed_statuses, list):
                allowed_statuses = []

            normalized_allowed_statuses = {
                str(value).strip().casefold().replace(" ", "_")
                for value in allowed_statuses
                if value is not None and str(value).strip()
            }
            user_education = user_profile.get("education_status")
            if isinstance(user_education, list):
                normalized_user_education = {
                    str(value).strip().casefold().replace(" ", "_")
                    for value in user_education
                    if value is not None and str(value).strip()
                }
            elif user_education is None or not str(user_education).strip():
                normalized_user_education = set()
            else:
                normalized_user_education = {
                    str(user_education).strip().casefold().replace(" ", "_")
                }

            if not normalized_user_education:
                missing.append("Education status")
            elif normalized_user_education.intersection(normalized_allowed_statuses):
                matched.append("Education status meets the scheme requirement")
            else:
                allowed_text = ", ".join(sorted(normalized_allowed_statuses))
                unmatched.append(f"Education status requirement: {allowed_text}")

        # 8. Age Limit Rule
        if "min_age" in scheme_rules or "max_age" in scheme_rules:
            min_age = scheme_rules.get("min_age", 0)
            max_age = scheme_rules.get("max_age", 120)
            user_age = user_profile.get("age")

            if user_age is None:
                missing.append("Age in years")
            elif min_age <= user_age <= max_age:
                matched.append(f"Age criterion satisfied ({user_age} years)")
            else:
                unmatched.append(f"Age limit range is {min_age}-{max_age} years (Provided: {user_age} years)")

        # 7. Category / Social Status (SC/ST/OBC/General)
        if "category_allowed" in scheme_rules:
            allowed_cats = [c.upper() for c in scheme_rules["category_allowed"]]
            user_cat = user_profile.get("category")

            if not user_cat:
                missing.append("Social Category (e.g. SC, ST, OBC, General)")
            elif user_cat.upper() in allowed_cats:
                matched.append(f"Social Category matches: {user_cat.upper()}")
            else:
                unmatched.append(f"Category restriction: Available for {', '.join(allowed_cats)}")

        # 8. Taxpayer Exclusion Rule
        taxpayer_rule = scheme_rules.get("is_taxpayer_excluded") or scheme_rules.get("disqualify_taxpayer")
        if taxpayer_rule:
            is_taxpayer = user_profile.get("is_taxpayer")
            if is_taxpayer is None:
                missing.append("Income Tax paying status (Yes/No)")
            elif is_taxpayer:
                unmatched.append("Excludes active income tax payers")
            else:
                matched.append("Non-taxpayer condition satisfied")

        # Determine overall status
        if unmatched:
            status = "NOT_MATCHED"
        elif missing:
            status = "UNKNOWN"
        else:
            status = "MATCHED"

        return {
            "status": status,
            "matched_criteria": matched,
            "unmatched_criteria": unmatched,
            "missing_criteria": missing
        }

eligibility_engine = EligibilityEngine()
