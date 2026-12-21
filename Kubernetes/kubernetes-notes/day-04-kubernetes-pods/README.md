# Day 04 — Kubernetes Pods (Concepts, YAML, Local Lab & Debugging)

> **Study Series:** Day-wise Kubernetes Learning & Revision Notes  
> **Primary Source:** [Day-33 | Kubernetes Pods | Deploy Your First App — Abhishek.Veeramalla](http://www.youtube.com/watch?v=-rDT9m1RKSA) (35m 11s)  
> **Focus:** Container vs. Pod, declarative YAML anatomy, setting up `kubectl` + Minikube, deploying and accessing your first Pod, Pod lifecycle/error states, debugging workflow, and key nuances omitted in basic tutorials.

---

## Table of Contents

1. [What Is a Pod? (Docker Container vs. K8s Pod)](#1-what-is-a-pod-docker-container-vs-k8s-pod)
2. [Anatomy of a Pod YAML Manifest](#2-anatomy-of-a-pod-yaml-manifest)
3. [Local Lab Setup (`kubectl` & Minikube)](#3-local-lab-setup-kubectl--minikube)
4. [Deploying, Accessing & Generating Pod YAML](#4-deploying-accessing--generating-pod-yaml)
5. [Pod Lifecycle Phases, Multi-Container Patterns & Error States](#5-pod-lifecycle-phases-multi-container-patterns--error-states)
6. [Debugging Workflow (`kubectl describe`, `logs`, `exec`, `port-forward`)](#6-debugging-workflow)
7. [Missing Concepts & Important Technical Clarifications](#7-missing-concepts--important-technical-clarifications)
8. [Summary Comparison Table](#8-summary-comparison-table)
9. [Quick Glossary for Fast Revision](#9-quick-glossary-for-fast-revision)
10. [Day-04 Interview Questions & Answers](#10-day-04-interview-questions--answers)
11. [Revision Checklist & Day-05 Preview](#11-revision-checklist--day-05-preview)

---

## 1. What Is a Pod? (Docker Container vs. K8s Pod)

A **Pod** is the smallest deployable unit in Kubernetes. Rather than running bare containers directly, Kubernetes wraps one or more tightly coupled containers inside a Pod that shares execution context.

![Standalone Docker Container vs. Kubernetes Multi-Container Pod](./images/01-docker-container-vs-k8s-pod.jpeg)

* **Most common setup (1 Pod = 1 container):** A declarative wrapper replacing long `docker run` CLI flags with a version-controlled YAML file.
* **Multi-container Pods (rare, specialized use cases):** When a helper container must be co-scheduled on the exact same machine with the main app, both live inside one Pod and share:
  * **Network namespace:** One Pod IP address; containers reach each other over `localhost:<port>` (so two containers in the same Pod *cannot* bind to the exact same port).
  * **Storage volumes:** Mounted directories (e.g., `emptyDir`) for exchanging logs, config files, or cached assets.
  * **Co-lifecycle:** Scheduled and terminated together on the same Worker Node.

> **Anti-pattern warning:** Do **not** pack your frontend, backend API, and database into a single multi-container Pod. That prevents scaling each tier independently.

---

## 2. Anatomy of a Pod YAML Manifest

Every Kubernetes object manifest shares **4 top-level required fields**: `apiVersion`, `kind`, `metadata`, and `spec`.

![Anatomy of a Kubernetes Pod YAML Manifest](./images/02-pod-yaml-anatomy.jpeg)

### Production-Aware Starter `pod.yaml`

```yaml
apiVersion: v1                  # Core API group for Pod
kind: Pod                       # Object type
metadata:
  name: nginx-pod               # Unique name within the namespace
  labels:                       # Key-value tags used by Services & controllers
    app: web
    env: dev
spec:
  restartPolicy: Always         # Options: Always (default), OnFailure, Never
  containers:
    - name: nginx
      image: nginx:stable       # Prefer pinned tags over :latest in real setups
      ports:
        - containerPort: 80     # Informational/documentation (NOT host port mapping!)
      resources:                # Prevents "noisy neighbor" CPU/memory starvation
        requests:
          cpu: "100m"
          memory: "128Mi"
        limits:
          cpu: "250m"
          memory: "256Mi"
```

---

## 3. Local Lab Setup (`kubectl` & Minikube)

### Install `kubectl` & Verify
Install `kubectl` from the [official Kubernetes docs](https://kubernetes.io/docs/tasks/tools/) matching your OS and CPU architecture (`amd64` / `x86_64` vs. `arm64` / Apple Silicon), then verify:

```bash
kubectl version --client
# Optional productivity alias:
alias k=kubectl
```

### Start a Local Cluster (`minikube` vs. `kind`)
* **Minikube** is beginner-friendly and widely used in tutorials. Run:
  ```bash
  minikube start --memory=4096 --cpus=2
  kubectl get nodes
  ```
  * *Driver note:* On Linux/modern macOS/Windows, the **`docker`** driver works smoothly out of the box. Legacy `hyperkit` shown in older macOS tutorials applies primarily to Intel Macs—on Apple Silicon Macs, use `docker`, `podman`, `qemu`, or `vfkit`.
* **`kind`** (Kubernetes IN Docker) runs Kubernetes nodes as Docker containers, making it faster to spin up multi-node or multiple throwaway clusters on one laptop once you outgrow single-node Minikube.

---

## 4. Deploying, Accessing & Generating Pod YAML

### Generate Starter YAML Quickly (Dry-Run Trick!)
Instead of copying YAML from a browser every time, let `kubectl` scaffold it:

```bash
kubectl run nginx-pod --image=nginx:stable --port=80 --dry-run=client -o yaml > pod.yaml
```

### Apply, Inspect & Delete

```bash
# Declarative create/update (preferred over imperative 'kubectl create -f')
kubectl apply -f pod.yaml

# Check Pod status, node placement, and Pod IP
kubectl get pods -o wide

# Access the Pod locally WITHOUT SSHing into Minikube:
kubectl port-forward pod/nginx-pod 8080:80
# Now open http://localhost:8080 or run: curl http://localhost:8080

# Alternative (inside the cluster network):
minikube ssh
curl http://<POD-IP>

# Delete the Pod
kubectl delete pod nginx-pod
# (or: kubectl delete -f pod.yaml)
```

---

## 5. Pod Lifecycle Phases, Multi-Container Patterns & Error States

![Kubernetes Pod Lifecycle Phases & Container Flow](./images/03-pod-lifecycle-and-probes.jpeg)

### The 5 Pod Phases
| Phase | Plain-Language Meaning |
|---|---|
| **`Pending`** | Accepted by the cluster, waiting for scheduling (`kube-scheduler`) or image download. |
| **`Running`** | Bound to a node and at least one container is created and running (or starting/restarting). |
| **`Succeeded`** | All containers exited cleanly with code `0` (typical for batch `Job`s, not web servers). |
| **`Failed`** | All containers terminated, and at least one exited with a non-zero error code. |
| **`Unknown`** | Control Plane lost contact with the Worker Node hosting the Pod. |

### Common Container Error States You Will Actually See
| Status | Most Likely Cause | First Place to Check |
|---|---|---|
| **`Pending`** (stuck) | Insufficient CPU/RAM on nodes, taints/tolerations mismatch, or unbound PVC | `kubectl describe pod` → `Events` (`FailedScheduling`) |
| **`ImagePullBackOff` / `ErrImagePull`** | Typo in image name/tag, private registry missing `imagePullSecrets`, or network issue | `kubectl describe pod` → `Events` |
| **`CrashLoopBackOff`** | App starts and crashes repeatedly (bad config, missing env var, syntax error) | `kubectl logs <pod> --previous` |
| **`OOMKilled`** (exit code `137`) | Container exceeded `resources.limits.memory` (or node ran out of memory) | `kubectl describe pod` → `Last State` |
| **`CreateContainerConfigError`** | Referenced ConfigMap or Secret does not exist | `kubectl describe pod` → `Events` |

### Init Containers vs. Sidecar Containers
* **Init Containers (`spec.initContainers`):** Run sequentially *to completion* before main app containers start (e.g., wait for a DB to respond, run schema prep, pull secrets).
* **Classic vs. Native Sidecar Containers:** Helper containers running alongside the main app (e.g., log collectors, Envoy proxy in service meshes). Modern Kubernetes supports **native sidecars** via `initContainers` configured with `restartPolicy: Always`, giving predictable startup order (before main app) and graceful shutdown (after main app).

---

## 6. Debugging Workflow

![4-Step Kubernetes Pod Debugging Workflow](./images/04-kubectl-debug-workflow.jpeg)

Use this 4-step escalation ladder whenever a Pod misbehaves:

```bash
# 1. Check status, restart count, node, and IP
kubectl get pods -o wide

# 2. Read scheduling, image pull, probe, and termination Events
kubectl describe pod nginx-pod

# 3. Inspect app stdout/stderr logs
kubectl logs nginx-pod                  # Basic logs (use pod/nginx-pod if preferred)
kubectl logs nginx-pod -f               # Stream logs live
kubectl logs nginx-pod -c <container>   # Pick specific container in a multi-container Pod
kubectl logs nginx-pod --previous       # Logs from the crashed container BEFORE restart!

# 4. Open an interactive shell inside the container (if it has sh/bash)
kubectl exec -it nginx-pod -- /bin/sh
# Tip: for minimal/distroless containers with no shell, use `kubectl debug` (ephemeral containers)!
```

---

## 7. Missing Concepts & Important Technical Clarifications

These details correct common beginner pitfalls and complete what Day-33 skipped:

1. **Who actually assigns the Pod's IP address?**
   * *Clarification:* The video attributes Pod IP assignment to `kube-proxy`. More precisely, the **CNI (Container Network Interface) plugin** (e.g., Calico, Cilium, Flannel, or Minikube's built-in networking) allocates each **Pod's IP** and enables Pod-to-Pod routing. **`kube-proxy`** implements **Service** routing/load balancing rules.
2. **`containerPort` is NOT Docker's `-p 80:80`:**
   * In `pod.yaml`, `ports[].containerPort` is mainly informational/documentation (and can be referenced by name in Services). It does **not** expose the port on your laptop or Worker Node host interface. Use **`kubectl port-forward`** for local debugging, or a **Service / Ingress** for real traffic.
3. **`kubectl create -f` vs. `kubectl apply -f`:**
   * `kubectl create -f` is **imperative**—it fails if the resource already exists and skips storing the `last-applied-configuration` annotation. Prefer **`kubectl apply -f`** for declarative, repeatable GitOps-style updates.
4. **`kubectl logs` syntax pitfall:**
   * Passing `kubectl logs pod nginx` fails because `logs` expects `<pod-name>` or `pod/<pod-name>` (not a space). Use `kubectl logs nginx` or `kubectl logs pod/nginx`.
5. **Pods are mostly immutable & ephemeral:**
   * Once scheduled, most Pod `spec` fields (node assignment, ports, volumes, env vars) cannot be edited in place (changing a container's `image` is one of the few allowed updates). Also, if a **bare Pod** is deleted or its node dies, it is **not** recreated. Production apps wrap the Pod template in a **Deployment**, **StatefulSet**, **DaemonSet**, or **Job/CronJob**.
6. **Pinned image versions:**
   * The docs sample `nginx:1.14.2` shown in older tutorials is outdated; use a current supported tag (like `nginx:stable` or a specific patch tag) rather than `:latest` or EOL versions.

---

## 8. Summary Comparison Table

| Feature | Standalone Docker | Bare Pod | Deployment (Next Topic) |
|---|---|---|---|
| **Manifest / CLI** | `docker run ...` flags | `pod.yaml` (`kind: Pod`) | `deployment.yaml` (`kind: Deployment`) |
| **Network identity** | Container bridge IP | Single Pod IP (from **CNI**) | Ephemeral Pod IPs behind a **Service** |
| **Self-healing** | Local restart flag only | Restarts *container* on same node; Pod lost if node dies | Recreates whole **Pod** on healthy nodes |
| **Horizontal scaling** | Manual | Not built-in | Declarative `replicas` + **HPA** |
| **Rolling updates** | Manual | Not supported | Built-in zero-downtime rollout & rollback |

---

## 9. Quick Glossary for Fast Revision

| Term | Plain-Language Meaning |
|---|---|
| **Pod** | Smallest deployable Kubernetes unit; wraps 1+ tightly coupled containers. |
| **CNI Plugin** | Networking addon (Calico, Cilium, Flannel) assigning Pod IPs and routing. |
| **`containerPort`** | Informational field declaring which port the app listens on inside the container. |
| **`kubectl apply` vs. `create`** | Declarative create-or-update (`apply`) vs. one-time strict creation (`create`). |
| **`kubectl port-forward`** | Opens a temporary local tunnel from your machine to a Pod/Service port for testing. |
| **Init Container** | Setup container running to completion before main containers start. |
| **Sidecar Container** | Supporting helper container sharing a Pod's network (`localhost`) and volumes. |
| **`restartPolicy`** | Pod-level rule controlling container restarts (`Always`, `OnFailure`, `Never`). |
| **`CrashLoopBackOff`** | Status indicating a container keeps crashing immediately after restarting with growing backoff delays. |
| **`ImagePullBackOff`** | Status indicating Kubernetes failed to pull the container image and is retrying. |
| **`OOMKilled` (137)** | Kernel killed the container for exceeding memory limits. |
| **Ephemeral Container** | Temporary debug container attached to a running Pod (`kubectl debug`) for distroless images. |

---

## 10. Day-04 Interview Questions & Answers

1. **Why does Kubernetes deploy Pods instead of bare containers?**  
   Pods provide a higher-level abstraction wrapping container execution specs declaratively in YAML and enabling tightly coupled helper containers (sidecars/init containers) to share a network namespace (`localhost`), IP address, and storage volumes—plus scheduling and lifecycle metadata.
2. **How do two containers inside the same Pod communicate?**  
   Via **`localhost:<port>`** because they share the same network namespace (and can also share files through mounted Pod volumes). Two containers in the same Pod cannot listen on the same port.
3. **Why shouldn't you deploy standalone Pods in production?**  
   A bare Pod has no controller watching it: if the Worker Node fails or someone deletes the Pod, it is gone for good. You also lack declarative scaling, rolling updates, and rollbacks—all provided by controllers like **Deployments**, **StatefulSets**, and **DaemonSets**.
4. **A Pod is stuck in `CrashLoopBackOff`. What commands do you run first?**  
   Run `kubectl describe pod <name>` to check Events, `Exit Code`, and `Last State` (e.g., `OOMKilled`), then run `kubectl logs <name> --previous` to inspect the crash logs from the failed container run before it restarted.
5. **What is the difference between `kubectl create -f` and `kubectl apply -f`?**  
   `create` is imperative and errors out if the resource already exists. `apply` is declarative—it creates the resource if missing or patches changes against the previously applied configuration.

---

## 11. Revision Checklist & Day-05 Preview

- [ ] Can explain **Container vs. Pod** and why two containers in one Pod talk over `localhost`.
- [ ] Remember the **4 required top-level YAML keys** (`apiVersion`, `kind`, `metadata`, `spec`).
- [ ] Installed `kubectl` and verified a local cluster (`minikube start` → `kubectl get nodes`).
- [ ] Practiced `dry-run=client -o yaml`, `kubectl apply -f`, `kubectl port-forward`, and deleting a Pod.
- [ ] Know the exact **4-step debugging flow** (`get -o wide` → `describe` → `logs -p/-f/-c` → `exec`).
- [ ] Can explain the difference between **CNI** (Pod IP) vs. **`kube-proxy`** (Services) and why **`containerPort`** ≠ `-p 80:80`.

### Next Up (Day 05 Preview)
* **Kubernetes Deployments & ReplicaSets** (how Deployments wrap Pod templates to unlock auto-healing, scaling, rolling updates, and rollbacks)

---

### TL;DR

* A **Pod** is Kubernetes' smallest deployable unit—a declarative YAML wrapper around one or more containers sharing one **Pod IP** (assigned by the **CNI plugin**), `localhost`, and **volumes**.
* Every manifest has 4 required keys: **`apiVersion`**, **`kind`**, **`metadata`**, and **`spec`** (add `resources.requests`/`limits` early!).
* Use **`kubectl apply -f`** (declarative) instead of `create -f`, and **`kubectl port-forward`** to reach Pods locally since `containerPort` is informational.
* Debug systematically: **`get pods -o wide`** → **`describe pod`** (Events/OOMKilled/scheduling) → **`logs (-p/-f/-c)`** → **`exec -it`**.
* Never rely on bare Pods in production—Day 05 moves up to **Deployments** for auto-healing, scaling, and rollouts.
