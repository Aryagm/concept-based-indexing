Update the concept index for this codebase. This refreshes `.concept-index.json` and `@concept` tags in source files to reflect recent changes.

## Steps

### 1. Read current index
Read `.concept-index.json` from the repo root. If it doesn't exist, tell the user to run `/index-init` first and stop.

### 2. Find changes
Run `git diff --name-only HEAD` to find modified files (staged and unstaged).
Run `git diff --name-only --diff-filter=A HEAD` to find newly added files.
Run `git diff --name-only --diff-filter=D HEAD` to find deleted files.

If there's no git history yet (new repo), compare the file_index in the current index against actual files on disk to find discrepancies.

### 3. Handle deleted files
For each deleted file:
- Remove it from `file_index`
- Remove it from any concept's `files` array
- No need to remove tags (file is gone)

### 4. Handle new files
For each new source file (skip binary files, generated files, migrations, node_modules, etc.):
- Read the file
- Determine which concept(s) it belongs to based on its path, imports, and content
- Add it to the appropriate concept(s) in `concepts[*].files` with a role
- Add it to `file_index`
- Add `@concept` header tags to the file

### 5. Handle modified files
For each modified file that's already in the index:
- Read the file
- Check if its concept assignment still makes sense
- If it now contains significant code for a different concept, update its assignments
- Update `@concept` tags if assignments changed

### 6. Check for new concepts
If new files suggest a concept that doesn't exist yet:
- Create the new concept entry with description, files, and related concepts
- Update related concepts' `related` arrays

### 7. Write updated index
Update `.concept-index.json` with:
- New `generated_at` timestamp
- All changes from steps 3-6
- Ensure `file_index` is consistent with `concepts`

### 8. Verify consistency
- Every file in `concepts[*].files[*].path` must exist in `file_index`
- Every file in `file_index` must appear in at least one concept's files
- Every file path must actually exist on disk (except intentionally deleted ones being cleaned up)

## Summary
When done, report:
- Files added to index
- Files removed from index
- Concept assignments changed
- New concepts created (if any)
