# Plain-language editorial review

The reference project's term “ASD-TSE100” refers to **ASD-STE100 Simplified Technical
English**. This project uses that name. [ASD-STE100's official site](https://asd-ste100.org/)
is the source for the standard. The review is informed by
[FilingLens's disclosed editorial approach](https://github.com/jpet121/FilingLens/blob/8b8734e4afa744c9de66e7d1018b71f4d4668b4e/docs/editorial-review.md).

## Scope

This is a local 20-check review of the human prose in README, Start here, Demo,
Examples, Running, Privacy, Troubleshooting, Human-first, Learning workflow and Release guidance.
Exact code, flags, paths, URLs, identifiers, license text, keywords and synthetic
caption wording are outside the prose screen. Those strings must stay technically exact.

| Local check | Status | Evidence |
| --- | --- | --- |
| Name the user's task before implementation | Met | README opening |
| Give a visible result | Met | Combined file and report described |
| Put the first action near the top | Met | One-command demo before architecture |
| Use imperative instructions | Met | Start here and recovery steps |
| Keep each instruction sentence focused | Met | Short actions in ordered steps |
| Use active voice where the actor matters | Met | User choices and program actions named |
| Name files and commands consistently | Met | Commands match the dispatcher and launchers |
| Define technical output terms near their use | Met | Architecture and verification tables |
| Distinguish named lists from upload ranges | Met | Scope instructions and exact-URL examples |
| Explain defaults and opt-ins | Met | Live, cache, data policy and review behavior |
| Give expected output with commands | Met | Demo and task/result table |
| Explain stops and recovery | Met | Troubleshooting and data guide |
| Keep limits beside the claim they restrict | Met | Verification and privacy boundaries |
| Avoid unsupported outcome or savings claims | Met | No speed, model-adherence or caption-accuracy guarantee |
| Use tables/lists for parallel choices | Met | Menu/setup/data examples |
| Preserve exact technical strings | Met | Code and identifiers excluded from prose rewrites |
| Validate every word against approved dictionary meanings | Not verified | No controlled-dictionary audit performed |
| Validate all technical noun/verb exceptions formally | Not verified | No formal exception lexicon reviewed |
| Test the guide with an independent first-time reader | Not verified | Automated fixture checks do not replace this test |
| Perform a full rule-by-rule standard review | Not verified | This local rubric covers only the stated prose checks |

Result: **16 local checks met; 4 not verified.** This is not a certification or a
claim of full ASD-STE100 compliance. It is not a copied score from another project.
Changes to the guide require a new scoped review. A readability score alone would
not establish correct technical language or usable instructions.
