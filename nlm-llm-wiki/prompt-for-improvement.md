{
    "skills_to_invoke": ["skill-creator,nlm-llm-wiki"],
    "context": "User have creates and preiliminary tested the skill, user noticed 3 distinct issues with the skill, and now want to create a plan for fixing them",
    "issues": {
        "Improper markdown handling":"The files uploaded to the gogole drive have a markdown formatting issues: all lines are bullets odf the bulleted list",
        "Cannot handle folder deletio":"If folder was present in the  memory bank, but then was deleted from the local memory bank, the skill will not notized it and the folder will remain on the google drive and notebookklm, the same with all folder files",
        "Expensive update opearation":"UPdating literallu replaces all existing giles content, which is expensive and time consumin and it can be optimized"
    }
    "user proposed solutions":{
        "Improper markdown handling":"Idntify the reason why the skill is not genrating markdown properly, use python markdown library to parse the markdown inputs",
        "Folder deletion":"This is a part of a larger problem - wiki does not track the state of the files, and this should be fixed. There is 2 options that user sees",
        "options":{
            "1.":["save state of each file in the json file and maintain it. This file is loaded along with the memory bank. ",
        "on each update, we read this state file, update only files that has changed, and load this state file to the memory bank (even though we never read it from remote it is better for it to be there)",
    ]
        }
    }
    "inputs": "Raw data, source code, or documents to process",
    "task": "Primary objective to accomplish",
    "steps": [
        "1. First action step",
        "2. Second action step"
    ],
    "scope": "In-scope: ... | Out-of-scope: ...",
    "constraints": [
        "Hard rule that must not be violated"
    ],
    "acceptance_criteria": [
        "Verification condition that confirms task completion"
    ],
    "fallback_behavior": "ask_clarification | halt | assume_and_document",
    "expected_output": "Format, structure, and style requirements"
}