# Natural action interruption

Capture the current local pose when a new cue arrives. Evaluate the destination action from its first frame, then call crossfadePose(source,target,elapsed) for at most 0.68 seconds. Apply character-specific IK, hand targets, body correctives and clothing contact after the crossfade. Keep root translation under the host support solver. Numeric tests do not prove natural movement.
