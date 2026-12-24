"""Bounded read-only official Team *fixture* projection at the private pipe.

The locked SDK is the producer, never the browser. This is not a team
scheduler or a permit, and does not enable Team on the real text gateway.
Only finite fixed enum/identity fields reach Host; drop producer prose.
"""
import re

STATES = {"observing", "fixture-complete", "team-complete", "incomplete", "withdrawn-locally"}
ROOT_STATES = {"awaiting-receipt", "received", "working", "reviewing", "settled",
               "unconfirmed", "withdrawn-locally"}
CHILD_STATES = {"created", "working", "settled", "failed"}
TASK_STATES = {"pending", "in_progress", "completed", "deleted"}
STAGES = {"root_received", "root_step", "child_created", "child_working", "child_settled",
          "child_failed", "task_pending", "task_update", "task_working", "task_completed",
          "task_deleted", "root_review", "root_complete", "root_incomplete", "root_withdrawn"}
FIXED = {"child_failed", "task_completed", "task_deleted", "root_complete",
         "root_incomplete", "root_withdrawn"}
TERMINAL = {"fixture-complete": ("settled", "root_complete"),
            "team-complete": ("settled", "root_complete"),
            "incomplete": ("unconfirmed", "root_incomplete"),
            "withdrawn-locally": ("withdrawn-locally", "root_withdrawn")}
MAX_EVENTS = 48


def _id(value, pattern):
    return type(value) is str and re.fullmatch(pattern, value) is not None


def _positive(value):
    return type(value) is int and 0 < value < 2**53


def _known(value, choices):
    return type(value) is str and value in choices


def _shape(value, keys, optional=()):
    return type(value) is dict and set(keys) <= set(value) <= set(keys) | set(optional)


def _enum_list(value, choices):
    return (type(value) is list and len(value) <= len(choices)
            and all(_known(item, choices) for item in value) and len(set(value)) == len(value))


def normalize_team(raw, task_id, revision, turn, *, source="dsh_local_fixture"):
    """Return a prose-free private observation or None. Caller owns identity."""
    try:
        if not (_id(task_id, r"[a-f0-9]{32}") and _positive(revision) and _positive(turn)):
            return None
        if (not _shape(raw, ("schema", "source", "taskId", "revision", "turn", "status", "root",
                             "children", "teamTasks", "events", "projectionIncomplete"))
                or type(raw["schema"]) is not int or raw["schema"] != 1
                or source not in {"dsh_local_fixture","deepseek_team","dsh_voice_team_fixture"} or raw["source"] != source or raw["projectionIncomplete"] is not False
                or raw["taskId"] != task_id or type(raw["revision"]) is not int or raw["revision"] != revision
                or type(raw["turn"]) is not int or raw["turn"] != turn or not _known(raw["status"], STATES)):
            return None
        root = raw["root"]
        if not (_shape(root, ("id", "state"), ("title",)) and root["id"] == "lead"
                and _known(root["state"], ROOT_STATES)):
            return None
        voice=source=="dsh_voice_team_fixture"
        children_raw, tasks_raw, events_raw = raw["children"], raw["teamTasks"], raw["events"]
        if any(type(value) is not list or len(value) > limit for value, limit in
               ((children_raw, 1 if voice else 2), (tasks_raw, 1 if voice else 2), (events_raw, MAX_EVENTS))):
            return None
        children, tasks = {}, {}
        for c in children_raw:
            if (not _shape(c, ("id", "state", "taskIds"), ("title",))
                    or not _id(c["id"], r"child-1" if voice else r"child-[12]") or c["id"] in children
                    or not _known(c["state"], CHILD_STATES)):
                return None
            children[c["id"]] = {k:c[k] for k in ("id", "state", "taskIds")}
        for t in tasks_raw:
            if (not _shape(t, ("teamTaskId", "teamTaskRevision", "status", "ownerId", "blockedBy", "ready"), ("title",))
                    or not _id(t["teamTaskId"], r"task-[1-9][0-9]{0,5}") or t["teamTaskId"] in tasks
                    or not _positive(t["teamTaskRevision"]) or not _known(t["status"], TASK_STATES)
                    or t["ownerId"] is not None and not _known(t["ownerId"], {"lead", *children})
                    or t["status"] in {"in_progress","completed"} and (t["ownerId"] is None or voice and t["ownerId"]!="child-1")
                    or type(t["ready"]) is not bool):
                return None
            tasks[t["teamTaskId"]] = {k:t[k] for k in ("teamTaskId", "teamTaskRevision", "status",
                                                        "ownerId", "blockedBy", "ready")}
        for c in children.values():
            if (not _enum_list(c["taskIds"], tasks) or
                    c["taskIds"] != [key for key,t in tasks.items() if t["ownerId"]==c["id"]]):
                return None
            c["taskIds"] = list(c["taskIds"])
        for task, t in tasks.items():
            deps = t["blockedBy"]
            if (not _enum_list(deps, tasks) or task in deps
                    or any(task in tasks[d]["blockedBy"] for d in deps)
                    or t["ready"] is not (t["status"] == "pending"
                                          and all(tasks[d]["status"] == "completed" for d in deps))):
                return None
            t["blockedBy"] = list(deps)
        events, task_revisions, task_history, child_history = [], {}, {}, {}
        root_step = root_review = False
        child_stage={"child_created":"created","child_working":"working",
                     "child_settled":"settled","child_failed":"failed"}
        task_stage={"task_pending":"pending","task_working":"in_progress",
                    "task_completed":"completed","task_deleted":"deleted"}
        for n, event in enumerate(events_raw, 1):
            if not _shape(event, ("sequence", "stage"), ("title", "summary", "fixed", "childId",
                                                         "teamTaskId", "teamTaskRevision")):
                return None
            stage = event["stage"]
            if (type(event["sequence"]) is not int or event["sequence"] != n or not _known(stage, STAGES)
                    or "fixed" in event and (type(event["fixed"]) is not bool or event["fixed"] != (stage in FIXED))):
                return None
            item = {"sequence": n, "stage": stage}
            if voice and root_review and stage.startswith(("child_","task_")):return None
            if stage.startswith("child_"):
                if not _known(event.get("childId"), children) or "teamTaskId" in event or "teamTaskRevision" in event:
                    return None
                ident=event["childId"]
                prior=child_history.get(ident)
                if (stage=="child_created" and prior is not None or
                    stage=="child_working" and prior!="created" or
                    stage in {"child_settled","child_failed"} and prior not in {"created","working"} or
                    voice and stage=="child_settled" and prior!="working"):
                    return None
                child_history[ident]=child_stage[stage]
                item["childId"] = ident
            elif stage.startswith("task_"):
                t, rev = event.get("teamTaskId"), event.get("teamTaskRevision")
                if (not _known(t, tasks) or not _positive(rev) or rev > tasks[t]["teamTaskRevision"]
                        or rev <= task_revisions.get(t, 0) or "childId" in event
                        or voice and rev!=task_revisions.get(t,0)+1):
                    return None
                prior=task_history.get(t)
                if (prior is None and (stage!="task_pending" or rev!=1) or prior=="deleted" or
                        stage=="task_working" and prior!="pending" or
                        stage=="task_completed" and prior!="in_progress" or
                        voice and (stage=="task_pending" and prior is not None or
                                   stage=="task_deleted" and prior not in {"pending","in_progress"})):
                    return None
                task_history[t]=task_stage.get(stage,prior)
                task_revisions[t] = rev
                item.update(teamTaskId=t, teamTaskRevision=rev)
            else:
                if any(key in event for key in ("childId", "teamTaskId", "teamTaskRevision")):
                    return None
                if stage=="root_received" and n!=1:
                    return None
                if stage=="root_step":
                    if root_step:return None
                    root_step=True
                if stage=="root_review":
                    if (root_review or not root_step or voice and (len(children)!=1 or len(tasks)!=1
                            or list(child_history.values())!=["settled"] or list(task_history.values())!=["completed"])):return None
                    root_review=True
            if stage in {"root_complete", "root_incomplete", "root_withdrawn"} and n != len(events_raw):
                return None
            events.append(item)
        if not events or events[0]["stage"] != "root_received":
            return None
        # Static terminal rows do not constitute a real tree observation:
        # every visible node / task must have its actual ordered lifecycle.
        if (any(child_history.get(key)!=c["state"] for key,c in children.items())
                or any(task_history.get(key)!=t["status"] or voice and task_revisions.get(key)!=t["teamTaskRevision"] for key,t in tasks.items())):
            return None
        status = raw["status"]
        if status=="fixture-complete" and source not in {"dsh_local_fixture","dsh_voice_team_fixture"} or status=="team-complete" and source!="deepseek_team":
            return None
        terminal = TERMINAL.get(status)
        if terminal is not None:
            if (root["state"], events[-1]["stage"]) != terminal:
                return None
        elif root["state"] in {"settled", "unconfirmed", "withdrawn-locally"} or events[-1]["stage"] in {
                "root_complete", "root_incomplete", "root_withdrawn"}:
            return None
        if status == "observing" and root["state"] != ("reviewing" if root_review else "working" if root_step else "received"):
            return None
        voice_shape=(len(children)==0 and len(tasks)==0 and not root_review or
                     len(children)==1 and len(tasks)==1 and root_review)
        if status in {"fixture-complete","team-complete"} and (not root_step
                or (not voice_shape if voice else not root_review or
                    (len(children)!=2 or len(tasks)!=2 if source=="dsh_local_fixture" else not children or not tasks))
                or not all(c["state"] == "settled" for c in children.values())
                or not all(t["status"] == "completed" for t in tasks.values())):
            return None
        return {"schema":1,"source":source,"taskId":task_id,"revision":revision,"turn":turn,
                "status":status,"root":{"id":"lead","state":root["state"]},
                "children":list(children.values()),"teamTasks":list(tasks.values()),
                "events":events,"projectionIncomplete":False}
    except (KeyError, TypeError, ValueError):
        return None


def advances_team(prior, current):
    """Never rewrite, remove, or revive an earlier observed event/identity."""
    if prior is None:
        return True
    for key in ("taskId", "revision", "turn", "source"):
        if current[key] != prior[key]:
            return False
    if prior["status"] != "observing":
        return prior == current
    if current["events"][:len(prior["events"])] != prior["events"]:
        return False
    if len(current["events"]) == len(prior["events"]):
        return prior == current
    old_tasks = {x["teamTaskId"]:x for x in prior["teamTasks"]}
    new_tasks = {x["teamTaskId"]:x for x in current["teamTasks"]}
    for key, old in old_tasks.items():
        new = new_tasks.get(key)
        if (new is None or new["teamTaskRevision"] < old["teamTaskRevision"]
                or new["teamTaskRevision"] == old["teamTaskRevision"] and
                {k:v for k,v in new.items() if k!="ready"} != {k:v for k,v in old.items() if k!="ready"}):
            return False
    children = {x["id"]:x for x in current["children"]}
    return all(c["id"] in children and
               (c["state"] not in {"settled","failed"} or children[c["id"]]["state"] == c["state"])
               for c in prior["children"])
