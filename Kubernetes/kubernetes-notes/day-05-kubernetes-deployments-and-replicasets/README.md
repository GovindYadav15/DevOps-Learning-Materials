# Day 05 — Kubernetes Deployments & ReplicaSets

> **Study Series:** Day-wise Kubernetes Learning & Revision Notes  
> **Primary Source:** [Day-34 | Kubernetes Deployment | ReplicaSets — Abhishek.Veeramalla](http://www.youtube.com/watch?v=lVKLkyuRWCY) (27m 38s)  
> **Focus:** Container vs. Pod vs. ReplicaSet vs. Deployment, YAML selector anatomy, auto-healing reconciliation loops, rolling updates & rollbacks, practical `kubectl` rollout commands, and production caveats often skipped in introductory demos.

*(Note: The source video description contains a copy-paste heading reading "DAY-33: KUBERNETES PODS"; the title and lecture cover Day-34 on Deployments and ReplicaSets.)*

---

## Table of Contents

1. [The Workload Hierarchy: Deployment → ReplicaSet → Pod → Container](#1-the-workload-hierarchy)
2. [Deployment YAML Anatomy & Selector Rules](#2-deployment-yaml-anatomy--selector-rules)
3. [How ReplicaSets Enforce Auto-Healing](#3-how-replicasets-enforce-auto-healing)
4. [Rolling Updates & Rollbacks (Deployment's True Superpower)](#4-rolling-updates--rollbacks)
5. [Hands-On Lab: Apply, Watch, Scale, Update & Rollback](#5-hands-on-lab-apply-watch-scale-update--rollback)
6. [Missing Concepts & Important Technical Clarifications](#6-missing-concepts--important-technical-clarifications)
7. [Other Workload Controllers (When NOT to Use a Deployment)](#7-other-workload-controllers)
8. [Summary Comparison Table](#8-summary-comparison-table)
9. [Quick Glossary for Fast Revision](#9-quick-glossary-for-fast-revision)
10. [Day-05 Interview Questions & Answers](#10-day-05-interview-questions--answers)
11. [Revision Checklist & Day-06 Preview](#11-revision-checklist--day-06-preview)

---

## 1. The Workload Hierarchy

In production Kubernetes, you generally avoid creating bare Pods or standalone ReplicaSets directly. Instead, you define a **Deployment**, which creates and supervises **ReplicaSets**, which in turn create and manage **Pods** wrapping your **containers**.

![Kubernetes Workload Hierarchy: Deployment to Container](./images/01-container-pod-rs-deployment.jpeg)

* **Container:** Runs your packaged app process (`OCI` image) via a runtime like `containerd` or `CRI-O`.
* **Pod (`kind: Pod`):** Smallest deployable unit; wraps 1+ tightly coupled containers with shared networking (`localhost`) and volumes.
* **ReplicaSet (`kind: ReplicaSet`, short name `rs`):** Controller maintaining a fixed count of identical Pods for **one** specific Pod template revision.
* **Deployment (`kind: Deployment`, short name `deploy`):** Declarative manager that creates a **new** ReplicaSet whenever your Pod template changes (e.g., new image tag, env var, or resource limit) so it can coordinate rolling updates and rollbacks across revisions.

---

## 2. Deployment YAML Anatomy & Selector Rules

Notice that Deployments use `apiVersion: apps/v1` (not `v1`, which is for Pods/Services). Every Deployment embeds a full **Pod template** inside `spec.template`.

![Deployment YAML Anatomy: How Selectors Link to Pods](./images/02-deployment-yaml-and-selectors.jpeg)

### Production-Aware `deployment.yaml`

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: nginx-deploy
  labels:
    app: web
spec:
  replicas: 3
  revisionHistoryLimit: 10          # Number of old ReplicaSets retained for rollback (default: 10)
  strategy:
    type: RollingUpdate             # Options: RollingUpdate (default) or Recreate
    rollingUpdate:
      maxSurge: 1                   # Max extra Pods allowed above desired count during rollout (default: 25%)
      maxUnavailable: 1             # Max Pods allowed unavailable during rollout (default: 25%)
  selector:
    matchLabels:
      app: web                      # MUST match spec.template.metadata.labels! (Immutable after creation)
  template:
    metadata:
      labels:
        app: web                    # Labels stamped onto every Pod spawned by this Deployment
    spec:
      containers:
        - name: nginx
          image: nginx:stable       # Changing this triggers a NEW ReplicaSet & rolling update
          ports:
            - containerPort: 80
          resources:
            requests:
              cpu: "100m"
              memory: "128Mi"
            limits:
              cpu: "250m"
              memory: "256Mi"
          readinessProbe:           # Ensures traffic & rollout wait until app is actually ready
            httpGet:
              path: /
              port: 80
            initialDelaySeconds: 3
            periodSeconds: 5
```

> **#1 Beginner YAML Mistake:** If `spec.selector.matchLabels` does not match `spec.template.metadata.labels`, the API Server rejects the manifest immediately. Also, `spec.selector` is **immutable** once a Deployment is created—you typically delete and recreate the Deployment if you need to change its selector.

---

## 3. How ReplicaSets Enforce Auto-Healing

Controllers run continuous watch loops comparing **desired state** (`etcd`) against **actual state** (cluster Pods).

![How ReplicaSet Enforces Auto-Healing (Reconciliation Loop)](./images/03-replicaset-autohealing-loop.jpeg)

1. **Desired State:** The Deployment sets `replicas: 3` and propagates that spec to its active ReplicaSet.
2. **Failure / Deletion:** A Pod is deleted accidentally, evicted due to node pressure, or its node goes offline.
3. **Drift Detection:** The ReplicaSet controller (inside `kube-controller-manager`) sees `actual (2) != desired (3)` via `kube-apiserver`.
4. **Parallel Replacement:** It immediately creates a new Pod object without waiting for the old Pod's termination grace period to finish; `kube-scheduler` binds it to a healthy Worker Node, and `kubelet` starts it.

*(Note: A ReplicaSet watches **labels**, not Pod creator history—if someone manually launches a standalone Pod whose labels match `spec.selector` inside the same namespace, the ReplicaSet can adopt or terminate it to keep total matching Pods equal to `replicas`!)*

---

## 4. Rolling Updates & Rollbacks

This is the main reason Kubernetes wraps a ReplicaSet inside a **Deployment** instead of having you manage a ReplicaSet directly.

![Zero-Downtime Rolling Update & Instant Rollback](./images/04-rolling-update-and-rollback.jpeg)

* **ReplicaSet** only maintains `N` copies of *one* template. Updating a bare ReplicaSet's image **does not** replace existing running Pods until they die.
* **Deployment** solves this by creating a **new ReplicaSet (`v2`)** whenever `spec.template` changes:
  1. Scales `RS v2` up (respecting **`maxSurge`**).
  2. Waits until new Pods pass **`readinessProbe`**.
  3. Scales `RS v1` down (respecting **`maxUnavailable`**).
  4. Keeps `RS v1` around at **`0` replicas** (up to `revisionHistoryLimit`) so **`kubectl rollout undo`** can scale `RS v1` right back up quickly if `v2` breaks!

---

## 5. Hands-On Lab: Apply, Watch, Scale, Update & Rollback

### Generate Starter YAML Fast
```bash
kubectl create deployment nginx-deploy --image=nginx:stable --replicas=3 --port=80 --dry-run=client -o yaml > deployment.yaml
```

### Deploy, Inspect All 3 Layers & Watch Auto-Healing
```bash
# Apply Deployment declaratively
kubectl apply -f deployment.yaml

# Inspect Deployment, ReplicaSet, and Pods together
kubectl get deploy,rs,pods -o wide

# Terminal 1: watch live Pod transitions
kubectl get pods -w

# Terminal 2: delete one Pod and observe parallel replacement
kubectl delete pod <pod-name-from-get-pods>
```

### Scaling, Updating & Rolling Back
```bash
# Quick imperative scale (or edit replicas in YAML and re-apply for GitOps!)
kubectl scale deployment nginx-deploy --replicas=5

# Trigger a rolling update to a new image tag
kubectl set image deployment/nginx-deploy nginx=nginx:1.27

# Track live rollout progress
kubectl rollout status deployment/nginx-deploy

# Inspect revision history (check old ReplicaSets with `kubectl get rs`)
kubectl rollout history deployment/nginx-deploy

# Roll back to previous revision (or pass --to-revision=1)
kubectl rollout undo deployment/nginx-deploy

# Gracefully restart all Pods (e.g., after updating a ConfigMap/Secret)
kubectl rollout restart deployment/nginx-deploy

# Pause/resume rollouts to batch multiple edits into one revision
kubectl rollout pause deployment/nginx-deploy
kubectl rollout resume deployment/nginx-deploy

# Cleanup
kubectl delete -f deployment.yaml
```

---

## 6. Missing Concepts & Important Technical Clarifications

These details sharpen what the introductory lecture glossed over:

1. **Deployment vs. ReplicaSet responsibility nuance:**
   * A Deployment is more than a passive wrapper—it specifically owns **rollout orchestration, revision history, `strategy` (`RollingUpdate`/`Recreate`), and rollback** *across* ReplicaSets. The ReplicaSet owns **keeping one revision's Pod count constant** (auto-healing & scaling).
2. **Zero-downtime isn't automatic without probes & graceful shutdown:**
   * Parallel Pod creation prevents waiting for termination, *but* production zero-downtime also typically requires:
     * **`readinessProbe`:** Keeps traffic off a newly spawned Pod until the app actually finishes booting (otherwise the rollout can mark a crashing/booting Pod ready too early).
     * **`preStop` hook / `terminationGracePeriodSeconds`:** Gives in-flight HTTP requests time to drain before `kubelet` sends `SIGKILL`.
     * **A `Service` (Day 06):** Provides a stable IP/DNS endpoint balancing traffic across healthy Pods.
     * **`PodDisruptionBudget` (`PDB`):** Limits how many Pods can be evicted simultaneously during voluntary node drains or cluster upgrades.
3. **`kubectl get all` does NOT show everything:**
   * Despite the name, `kubectl get all` omits key objects like **ConfigMaps, Secrets, Ingresses, PersistentVolumeClaims (PVCs), NetworkPolicies, ServiceAccounts, Roles/RoleBindings, and CRDs**. To list all namespaced resource types supported in your cluster, run:
     ```bash
     kubectl api-resources --verbs=list --namespaced -o name | xargs -n 1 kubectl get --show-kind --ignore-not-found -n <namespace>
     ```
4. **`RollingUpdate` vs. `Recreate` strategy:**
   * **`RollingUpdate` (default):** Gradually replaces Pods using `maxSurge` and `maxUnavailable` (both default to `25%` of `replicas`). Note that both `v1` and `v2` run briefly together, so database/API changes usually need backward compatibility!
   * **`Recreate`:** Terminates **all** old Pods *before* creating new ones. Causes brief downtime, but helps when an app cannot run two versions side by side or shares a single-writer (`ReadWriteOnce`) volume.
5. **Avoid fighting an HPA with hardcoded `replicas`:**
   * Later, when you attach a **Horizontal Pod Autoscaler (HPA)**, remove `spec.replicas` from your GitOps/CI Deployment manifest (or configure drift ignore)—otherwise running `kubectl apply` or Argo CD sync resets scaled-up Pods right back down!
6. **Legacy `ReplicationController` vs. `ReplicaSet`:**
   * `ReplicaSet` replaced the older `ReplicationController` by adding **set-based selectors** (`matchExpressions`: `In`, `NotIn`, `Exists`, `DoesNotExist`) in addition to equality-based `matchLabels`.

---

## 7. Other Workload Controllers

Deployments fit **stateless** apps well, while specialized workloads use sibling controllers:

| Controller | Best Use Case | Key Difference vs. Deployment |
|---|---|---|
| **Deployment** | Stateless web apps, REST APIs, microservices | Interchangeable Pods with random names; easy horizontal scaling |
| **StatefulSet** | Databases (PostgreSQL, MySQL), queues (Kafka) | Stable Pod names (`db-0`, `db-1`), ordered start/stop, dedicated per-Pod PVCs |
| **DaemonSet** | Node agents (log shippers, Prometheus Node Exporter, CNI) | Runs one Pod on every (or matching) Worker Node automatically |
| **Job / CronJob** | One-off migrations, backups, scheduled scripts | Runs Pods until successful completion (exit `0`), then stops |

---

## 8. Summary Comparison Table

| Dimension | Bare Pod | ReplicaSet (`rs`) | Deployment (`deploy`) |
|---|---|---|---|
| **API Version** | `v1` | `apps/v1` | `apps/v1` |
| **Maintains replica count (auto-healing)?** | No | Yes | Yes (via managed ReplicaSet) |
| **Supports rolling updates (`v1 → v2`)?** | No | No (template edit won't replace live Pods) | Yes (`RollingUpdate` or `Recreate`) |
| **Built-in rollback history?** | No | No | Yes (`revisionHistoryLimit`, default `10`) |
| **Recommended for production?** | Rarely (debugging/one-offs) | Rarely directly | Standard choice for stateless apps |

---

## 9. Quick Glossary for Fast Revision

| Term | Plain-Language Meaning |
|---|---|
| **Deployment** | High-level `apps/v1` resource orchestrating ReplicaSets, rolling updates, and rollbacks for stateless apps. |
| **ReplicaSet (`rs`)** | Controller maintaining an exact count of matching Pods for one Pod template revision. |
| **Reconciliation Loop** | Continuous watch cycle aligning live cluster state with YAML desired state. |
| **`selector.matchLabels`** | Immutable label filter telling a Deployment/ReplicaSet which Pods it owns. |
| **`maxSurge`** | Max extra Pods allowed above `replicas` during a rolling update. |
| **`maxUnavailable`** | Max Pods allowed offline/unready during a rolling update. |
| **`revisionHistoryLimit`** | How many old zero-replica ReplicaSets Kubernetes retains for rollback (default `10`). |
| **`Recreate` Strategy** | Kills all existing Pods first before starting the new version (brief downtime). |
| **`PodDisruptionBudget` (`PDB`)** | Policy protecting minimum available Pods during voluntary drains/upgrades. |
| **`kubectl get -w`** | Streams live Kubernetes object updates without re-running `get` repeatedly. |
| **`kubectl rollout undo`** | Reverts a Deployment back to a previous ReplicaSet revision. |
| **StatefulSet / DaemonSet** | Sibling controllers for stateful ordered apps (`StatefulSet`) and per-node agents (`DaemonSet`). |

---

## 10. Day-05 Interview Questions & Answers

1. **What is the difference between a Container, a Pod, and a Deployment?**  
   A **Container** packages and runs a single process; a **Pod** is Kubernetes' declarative wrapper around one or more tightly coupled containers sharing IP/storage; a **Deployment** manages Pod counts, auto-healing, rolling updates, and rollbacks by orchestrating **ReplicaSets**.
2. **What is the difference between a Deployment and a ReplicaSet?**  
   A **ReplicaSet** ensures a specified number of identical Pods for one template version stay running. A **Deployment** sits above ReplicaSets to handle versioned updates—spinning up a new ReplicaSet when the Pod template changes, shifting replicas safely, and keeping old ReplicaSets scaled to zero for rollbacks.
3. **If you update the container image in a standalone ReplicaSet, what happens to running Pods?**  
   Existing Pods keep running the **old** image because a ReplicaSet only cares about the Pod count, not template changes. New Pods only pick up the updated image when old ones are deleted or replaced. A **Deployment** automates that replacement cleanly.
4. **Why must `spec.selector.matchLabels` match `spec.template.metadata.labels`?**  
   The Deployment's ReplicaSet uses `selector` to track which Pods it owns and stamps `template.metadata.labels` onto every Pod it creates. If they don't match, it would lose track of its own Pods—so the API Server rejects mismatched manifests.
5. **What does `kubectl get all` miss?**  
   It omits several key resource types including **ConfigMaps, Secrets, Ingresses, PVCs, NetworkPolicies, ServiceAccounts, RBAC objects, and CRDs**—query them explicitly or via `kubectl api-resources`.

---

## 11. Revision Checklist & Day-06 Preview

- [ ] Can draw and explain **Deployment → ReplicaSet → Pod → Container**.
- [ ] Remember `apiVersion: apps/v1` and why `selector.matchLabels` must match `template.metadata.labels`.
- [ ] Tested live auto-healing with `kubectl get pods -w` + `kubectl delete pod`.
- [ ] Practiced `kubectl set image`, `kubectl rollout status`, `kubectl rollout history`, and `kubectl rollout undo`.
- [ ] Understand **`maxSurge` / `maxUnavailable`**, **`Recreate` vs. `RollingUpdate`**, and why **`readinessProbe`** matters for zero-downtime releases.
- [ ] Know what `kubectl get all` leaves out and when to pick **StatefulSet / DaemonSet / Job** instead.

### Next Up (Day 06 Preview)
* **Kubernetes Services & Networking** (`ClusterIP`, `NodePort`, `LoadBalancer`, label selectors, CoreDNS, and how stable traffic reaches ephemeral Deployment Pods)

---

### TL;DR

* Production stateless apps use **`Deployment` → `ReplicaSet` → `Pod` → `Container`** (`apiVersion: apps/v1`), rarely bare Pods or standalone ReplicaSets.
* **ReplicaSets** enforce Pod counts and auto-healing via reconciliation loops; **Deployments** orchestrate versioned **rolling updates** and **rollbacks** across ReplicaSets.
* Always align **`spec.selector.matchLabels`** with **`spec.template.metadata.labels`** (`selector` is immutable once created), and pair rollouts with **`readinessProbe`** for safer zero-downtime traffic shifting.
* Essential rollout toolkit: **`kubectl apply -f`**, **`get pods -w`**, **`set image`**, **`rollout status / history / undo / restart`**, and remembering **`kubectl get all`** skips Secrets/ConfigMaps/Ingresses/PVCs.
* Keep `RollingUpdate` (`maxSurge`/`maxUnavailable`) for backward-compatible releases, use `Recreate` when versions can't coexist, and switch to **StatefulSet / DaemonSet / Job** when workloads aren't stateless services.
