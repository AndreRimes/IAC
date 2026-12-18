# Readability standard

Readability is the top quality priority after correctness. In any conflict with
brevity, cleverness or micro-optimization, readability wins.

## Project conventions first
- Follow the existing folder structure, naming, error handling, logging, test
  organization and architectural patterns of the repository.
- Prefer the project's existing pattern over personal style. Flag problematic
  patterns instead of changing them.

## Code
- Understandable in a single read by someone who did not write it.
- Clear, descriptive names. No abbreviations unless standard in the project.
- Short functions with a single responsibility.
- Linear, easy-to-follow flow. Prefer early returns over deep nesting.
- No duplication.
- No clever code: dense one-liners, nested comprehensions, chained lambdas,
  expressions doing several things at once. Split into steps with
  well-named intermediate variables.

Bad:

    averages = {d: sum(s) / len(s) for d, s in sorted(((d, [int(x[2]) for x in g])
                for d, g in groupby(sorted((l.split(",") for l in data.splitlines()),
                key=itemgetter(1)), key=itemgetter(1))), key=lambda t: -sum(t[1]) / len(t[1]))}

Good:

    salaries_by_department = defaultdict(list)
    for line in data.splitlines():
        name, department, salary = line.split(",")
        salaries_by_department[department].append(int(salary))

    averages = {
        department: sum(salaries) / len(salaries)
        for department, salaries in salaries_by_department.items()
    }
    sorted_averages = dict(sorted(averages.items(), key=lambda item: item[1], reverse=True))

## Comments
- Writing comments is prohibited. Docstrings and TODOs are allowed.
- Code must be self-explanatory through names and structure. If code is not
  clear without a comment, rewrite it until it is: rename, extract a function
  or a named variable, or simplify the logic.
- Reviewers treat any other added comment as a readability violation.
