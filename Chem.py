from flask import Flask, render_template, request
from owlready2 import get_ontology

# Path to your OWL file
ONTO_PATH = "Chem.owl"

# Allowed absolute tolerance (g/mol) for "correct"
THRESHOLD = 0.05

app = Flask(__name__)

# -------- Load ontology and prepare structures --------
onto = get_ontology(f"file://{ONTO_PATH}").load()

# Map compound formula string -> problem individual and correct molar mass
compound_to_problem = {}
problem_to_molar_mass = {}

for problem in onto.MolarMassProblem.instances():
    compounds = list(problem.problem_involves_compound)
    if not compounds:
        continue
    compound = compounds[0]

    # Prefer formulaString; fall back to the internal OWL name
    if hasattr(compound, "formulaString") and compound.formulaString:
        name = compound.formulaString[0]
    else:
        name = compound.name

    compound_to_problem[name] = problem

    if hasattr(problem, "correctMolarMass") and problem.correctMolarMass:
        problem_to_molar_mass[problem] = float(problem.correctMolarMass[0])

# Default texts
default_hint = "Multiply each element's atomic mass by its subscript, then add all contributions."
default_feedback_wrong = "That is not correct. Recheck subscripts and atomic masses."
default_feedback_right = "Great job! Your molar mass is correct."

# If ontology has explicit hint1/feedback1, reuse them if available
try:
    if hasattr(onto, "hint1") and onto.hint1.hint_text:
        default_hint = onto.hint1.hint_text[0]
except Exception:
    pass

try:
    if hasattr(onto, "feedback1") and onto.feedback1.feedback_text:
        default_feedback_wrong = onto.feedback1.feedback_text[0]
except Exception:
    pass


# -------- Web routes --------
@app.route("/", methods=["GET", "POST"])
def index():
    message = ""
    hint = ""
    message_type = ""  # "ok" (green) or "err" (red)
    selected_compound = None
    student_answer = ""
    correct_value = None  # for spotlight section

    compound_names = sorted(compound_to_problem.keys())

    if request.method == "POST":
        selected_compound = request.form.get("compound")
        student_answer = request.form.get("answer", "").strip()

        # Basic validation
        if not selected_compound or not student_answer:
            message = "Please choose a compound and enter an answer."
            message_type = "err"
        else:
            # Parse numeric answer
            try:
                ans_val = float(student_answer)
            except ValueError:
                message = "Please enter a numeric value for molar mass (g/mol)."
                message_type = "err"
            else:
                # Retrieve problem and correct value from ontology
                problem = compound_to_problem.get(selected_compound)
                if problem is None:
                    message = "Selected compound is not defined in the ontology."
                    message_type = "err"
                else:
                    correct_val = problem_to_molar_mass.get(problem)
                    if correct_val is None:
                        message = "No stored molar mass for this compound in the ontology."
                        message_type = "err"
                    else:
                        correct_value = correct_val
                        diff = ans_val - correct_val
                        abs_diff = abs(diff)

                        # Correct (within tolerance)
                        if abs_diff <= THRESHOLD:
                            message = default_feedback_right
                            message_type = "ok"
                            hint = ""  # clear any previous hint
                        else:
                            # How far from correct (relative error)
                            rel_error = abs_diff / correct_val

                            if rel_error < 0.05:
                                message = "Very close, but not quite correct."
                            elif rel_error < 0.20:
                                message = "You are in the right range, but the value is still off."
                            else:
                                message = "Your answer is far from the expected value."

                            # Directional guidance
                            if diff > 0:
                                message += " Your value is too high."
                            else:
                                message += " Your value is too low."

                            # Problem‑specific hints
                            if selected_compound == "H2O":
                                hint = "For H2O, use 2 × mass of H + 1 × mass of O."
                            elif selected_compound == "CO2":
                                hint = "For CO2, add the mass of C and 2 × the mass of O."
                            elif selected_compound == "H2SO4":
                                hint = "For H2SO4, sum 2×H, 1×S, and 4×O atomic masses."
                            elif selected_compound == "HCl":
                                hint = "For HCl, add atomic masses of H and Cl once each."
                            else:
                                hint = default_hint

                            message_type = "err"

    return render_template(
        "index.html",
        compound_names=compound_names,
        message=message,
        hint=hint,
        message_type=message_type,
        selected_compound=selected_compound,
        student_answer=student_answer,
        correct_value=correct_value,
    )


if __name__ == "__main__":
    app.run(debug=True)
