{
    "skills_to_invoke": ["gwscli-wrapper, planning skill"],
    "context": "There is a skill for interacting with google workspace CLI wrapper and creating documents",
    "current_capabilities":"Read in the SKILL.md",
    "lacked capabilities":"read document comments, read document editing suggestion",
    "inputs": "gwscli wrapper",
    "task": "Add the ability to read docuemnt comments for the skill",
    "abiility specification":"This should be a modification to the current document reader API. There should be a separate command line argument '--include-comments' '--include-suggestions' If it is set, then along with the document context, the comment to the document will be also read",
    "how comments should de displayed":"To do this, you should idenitfy how documents are presented in the json response layout The user want the to be display in a way, that attached artifact descrives (it should not mathch this layout 100% but the main idea that comment is tied to a particular section of the docuemnt",

    "steps": [
        "1. Read current skill capabilities",
        "2. read the test document located at id 1Ju9PjLsxq37TrXDVk9VJT4gC5nbykmTzmjY5Vshrmtc ",
        "3. Identify how comments and edit suggested are structured in the json response",
        "4. Invoke planning skill and Then construct a plan to modify current document reader API to be able to include coments and suggestions"
    ],
    "scope": "In-scope: Planning the inplemetatin of document and suggestin parser | Out-of-scope: Implementing it yet",
    "constraints": [
        "1. Do not make any modification to the wrapper yet, do not modify the document that you are investigating yet"
    ],
    "acceptance_criteria": [
        "Capabilities are invetigate and plan presented to the user, polan should be writen to the separate file"
    ],
    "fallback_behavior": "If you cnoot read the document using gwscli then halt and document thenissue and aks for user help",
    "expected_output": "Structured makrdown plan, written in a seaprate file"
}
How user want document to be diplayed in the markdown format:
---
The document content
---
---
Commentator name
Comment for this section bla bla bla
---
The suggestion should be displayed in a similar way, with the suggestion tied to the specific section of the document it pertains to. Each comment and suggestion should be clearly marked and separated from the main document content for easy readability.