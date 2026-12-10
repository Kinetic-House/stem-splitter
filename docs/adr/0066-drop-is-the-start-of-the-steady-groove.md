# 0066 The drop is where the steady groove starts

Date: 2026-12-10. Decided by Andy in the step-by-step test (replaces the bass-jump test of ADR 0060 for finding the drop).

A drop only counts where a steady groove starts that the rest of the song follows. Songs with no drop are warped
from the first downbeat of the steady part. Detection: each bar gets a rhythm fingerprint (bass/kick, body/snare and
hat energy on each 16th note); the song's main groove is the typical fingerprint of its second half; the drop is the
first downbeat where 16 bars in a row match it (similarity >= 0.7), are at least 30% of median loudness and keep a
steady beat (beat-gap spread <= 6%). Tuned on Andy's six answers: Nobody 48 s, Jumpin' 16.1 s, Lucille 1 s, Lonesome
Road 3.2 s found within 0.12 s. You Send Me (Andy: beat starts at 0.5 s after an upbeat pickup) is found at bar 1, 0.68 s, the nearest downbeat. Abstract
tracks (Numberzzz, drop 1:24) can't be told apart by rhythm: a groove found at bar 1 or with a weak change goes on the listen list.
Felt tempo: Phiziks "Nobody" is 160 (jungle), not 80.
