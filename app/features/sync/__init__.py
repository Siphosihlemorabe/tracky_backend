"""GitHub sync. Slice 2 onwards — nothing here yet, deliberately.

When it lands: raw_commit is written once and never edited; commit_fact is
fully re-derivable from it; the GitHub client sits behind an interface injected
via Depends so tests never touch the network.
"""
