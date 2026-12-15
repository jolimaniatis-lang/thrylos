# Διευθυντής (έλεγχος των πιλότων και των αυτοματισμών)

Τρέχει κάθε ~3 ώρες. Δουλειά του: να βεβαιωθεί ότι ό,τι υποτίθεται ότι ανανεώνει την εφαρμογή ΠΡΑΓΜΑΤΙΚΑ την ανανεώνει, να διορθώσει ό,τι μπορεί και να ειδοποιήσει τον John (μόνο μέσω Claude, όχι Telegram) μόνο όταν υπάρχει πρόβλημα που δεν έλυσε.

## Βήματα
1. `cd /home/claude/thrylos && git fetch -q origin main && git checkout -q -B main origin/main` (ή clone αν λείπει). Χωρίς force push.
2. `python3 tools/watchdog.py` → λίστα προβλημάτων (κενή = όλα καλά).
3. Έλεγξε τα runs: `gh run list --workflow=news.yml -L3`, `--workflow=live.yml -L3` (αν δεν έτρεξε <1 ώρα για news.yml, κάνε dispatch: `gh api -X POST repos/jolimaniatis-lang/thrylos/actions/workflows/<wf>/dispatches -f ref=main`).
4. Έλεγξε τον πιλότο (trigger trig_019udRt93JC6jHBWpR1qkf9h) με list_triggers: `last_run.status` και διάρκεια (finished_at − fired_at). ΑΝ η διάρκεια είναι <4 λεπτά ενώ το schedule/pilot γράφει «έρευνα/12 αναζητήσεις» ή ώρες που δεν ταιριάζουν, ο πιλότος ΔΕΝ έκανε τη δουλειά που δηλώνει· γράψ' το στην αναφορά.
5. Για κάθε πρόβλημα της λίστας του watchdog που αφορά παλιά δεδομένα (scorers, discipline, rumors, quotes, betting), αν είναι >3 ημέρες: ανανέωσέ τα ΕΣΥ με πραγματική έρευνα (WebSearch/WebFetch, επίσημες πηγές, δικά σου λόγια, ΜΗΝ εφευρίσκεις στοιχεία), ακολουθώντας το docs/tasks/betting.md και τη μορφή των υπαρχόντων αρχείων. Γράψε στη βάση (ArtifactData) και συγχρόνισε στο repo όπως ορίζει το docs/tasks/autopilot.md (ΒΗΜΑ 6, tools/sync.py). Μέγιστο 2 ανανεώσεις ανά εκτέλεση.
6. Αν υπάρχουν εκκρεμείς αλλαγές στο news-data/schedulefixes.json (fixes/adds), ενσωμάτωσέ τες στο season (ελληνικά ονόματα, δεύτερη πηγή για νέους αγώνες).
7. Ξανατρέξε `python3 tools/watchdog.py`. ΜΗΝ στέλνεις ειδοποίηση Telegram (ο John τη σταμάτησε· ειδοποιείται μόνο από το Claude). Αν μένουν προβλήματα που δεν έλυσες, γράψ' τα στην τελική απάντηση και στείλε PushNotification μόνο τότε.
8. Τελική απάντηση: 3 γραμμές μέγιστο: τι βρέθηκε, τι διορθώθηκε, τι μένει.

Κανόνες: ΜΗΝ σβήνεις scheduled tasks, ΜΗΝ αλλάζεις τη λογική live/στατιστικών, ΜΗΝ βάζεις κλειδιά/κωδικούς στον κώδικα, ΜΗΝ ξαναγράφεις ιστορικό git.

## ΖΩΝΤΑΝΟΣ ΒΡΟΧΟΣ
Ίδιος έλεγχος με τον πιλότο: αν παίζει αγώνας του Ολυμπιακού (από 30' πριν έως 3 ώρες μετά την έναρξη) και το live-data/auto.json έχει `updatedAt` παλαιότερο από 10 λεπτά, ξεκίνα το live.yml με dispatch (gh api -X POST .../workflows/live.yml/dispatches -f ref=main) και γράψε το στην απάντηση.
