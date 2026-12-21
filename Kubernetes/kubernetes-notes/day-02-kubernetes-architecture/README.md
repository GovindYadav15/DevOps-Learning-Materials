# Day 02 — Kubernetes Architecture (Control Plane & Data Plane)

> **Study Series:** Day-wise Kubernetes Learning & Revision Notes  
> **Primary Source:** [Day-31 | Kubernetes Architecture Using Examples — Abhishek.Veeramalla](http://www.youtube.com/watch?v=gywke3XiNC0) (25m 30s)  
> **Focus:** Deep dive into Control Plane and Worker Node (Data Plane) components, end-to-end Pod creation flow, architectural clarifications, and current Kubernetes updates (through v1.38).

---

## Table of Contents

1. [Fun Fact & Day-01 Recap](#1-fun-fact--day-01-recap)
2. [Docker vs. Kubernetes Execution Model](#2-docker-vs-kubernetes-execution-model)
3. [Full Cluster Architecture: Control Plane & Data Plane](#3-full-cluster-architecture-control-plane--data-plane)
4. [Control Plane Components (The Brain)](#4-control-plane-components-the-brain)
5. [Worker Node / Data Plane Components (The Muscle)](#5-worker-node--data-plane-components-the-muscle)
6. [Step-by-Step Request Flow: What Happens When You Create a Pod?](#6-step-by-step-request-flow-what-happens-when-you-create-a-pod)
7. [Missing Concepts & Important Clarifications](#7-missing-concepts--important-clarifications)
8. [Summary Comparison Table](#8-summary-comparison-table)
9. [Quick Glossary for Fast Revision](#9-quick-glossary-for-fast-revision)
10. [Day-02 Interview Questions & Answers](#10-day-02-interview-questions--answers)
11. [Revision Checklist, Assignment & Day-03 Preview](#11-revision-checklist-assignment--day-03-preview)

---

## 1. Fun Fact & Day-01 Recap

* **Why is Kubernetes called `K8s`?** It is a numeronym: **`K`** + **8 letters** (`ubernete`) + **`s`**. (The same pattern gives `i18n` for *internationalization*.)
* **Bridge from Day 01:** You need Kubernetes' architecture because standalone Docker leaves four gaps at scale:
  1. Single-host blast radius (no clustering)
  2. No native auto-healing
  3. No built-in auto-scaling + load balancing
  4. Missing enterprise capabilities (RBAC, firewalls, cloud integrations, extensibility)

---

## 2. Docker vs. Kubernetes Execution Model

Rather than memorizing component lists blindly, compare running **one container in Docker** against running **one Pod in Kubernetes**.

![Docker Single Host vs Kubernetes Master and Worker Execution](./images/01-docker-vs-k8s-pod-creation.jpeg)

* **In standalone Docker:** You run `docker run` directly on a host. **Docker Engine (`dockerd`)** hands execution to **`containerd` / `runc`**, and networking uses Docker's local **`docker0` bridge**.
* **In Kubernetes:** You run `kubectl` against the **Control Plane** (never directly against a Worker Node). The Control Plane coordinates state, picks a Worker Node, and instructs **`kubelet`** to launch a **Pod** via a **CRI-compliant container runtime**.

---

## 3. Full Cluster Architecture: Control Plane & Data Plane

A production Kubernetes cluster splits responsibilities across two planes:
* **Control Plane (Master nodes):** Decides *what* should run, *where* it should run, and repairs drift. Production clusters typically run **multiple Control Plane nodes** (often 3 or 5) behind a load balancer for High Availability (HA).
* **Data Plane (Worker nodes):** Runs the actual user workloads inside **Pods** and serves network traffic.

![Full Kubernetes Control Plane and Data Plane Architecture](./images/02-kubernetes-control-and-data-plane.jpeg)

---

## 4. Control Plane Components (The Brain)

| Component | Core Responsibility | Key Details to Remember |
|---|---|---|
| **`kube-apiserver`** | Cluster front door & REST API hub | Validates authentication, authorization (RBAC), and admission rules; the **only** component that talks directly to `etcd`. |
| **`etcd`** | Consistent key-value state store | Stores the entire cluster's desired state, configs, Secrets metadata, and object definitions. Needs regular backups! |
| **`kube-scheduler`** | Pod placement engine | Watches for Pods with no assigned `nodeName`, filters suitable nodes (resources, taints/tolerations, affinity), scores them, and binds the Pod to the winning node. |
| **`kube-controller-manager`** | Runs built-in reconciliation loops | Packages multiple controllers (Node, ReplicaSet, Deployment, Job, Endpoints, ServiceAccount) into one binary to drive *actual state → desired state*. |
| **`cloud-controller-manager` (optional)** | Cloud provider integration layer | Bridges Kubernetes with AWS/Azure/GCP APIs (Node, Route, and Service controllers). Not needed for bare-metal/on-prem clusters. |

### Why `etcd` Needs Odd Node Counts in Production (HA)
In HA clusters, `etcd` runs using the **Raft consensus algorithm** and requires a strict **quorum** (`floor(N/2) + 1`) to accept writes:
* **3 nodes** → quorum = 2 (tolerates **1** node failure)
* **5 nodes** → quorum = 3 (tolerates **2** node failures)
* **4 nodes** → quorum = 3 (still tolerates only **1** failure—no extra fault tolerance over 3!)

---

## 5. Worker Node / Data Plane Components (The Muscle)

Every Worker Node runs these core components:

| Component | Core Responsibility | Key Details to Remember |
|---|---|---|
| **`kubelet`** | Node agent | Registers the node, watches assigned Pods via the API Server, instructs the container runtime to start containers, runs probes (`liveness`/`readiness`/`startup`), and reports status back. |
| **`kube-proxy`** *(optional)* | Service traffic routing rules | Maintains node-level networking rules (`iptables` or `nftables`) so requests to a Kubernetes **Service** load-balance across healthy backend Pods. Can be replaced by eBPF-based CNIs like Cilium. |
| **Container Runtime** | Image pull & container execution | Software implementing the **Container Runtime Interface (CRI)**—typically **`containerd`** or **`CRI-O`**. |

### Essential Cluster Add-Ons (Often Forgotten in Basic Diagrams)
Beyond the core binaries above, almost every functional cluster also runs **add-ons**:
* **DNS (`CoreDNS`):** Resolves Service names like `payments.prod.svc.cluster.local` to cluster IPs.
* **CNI Plugin:** Assigns Pod IP addresses and handles cross-node Pod-to-Pod networking (e.g., **Calico**, **Cilium**, **Flannel**).
* **Monitoring & Logging:** Metrics agents (e.g., Prometheus, `metrics-server` for HPA) and centralized log shippers.
* **Web UI / Dashboard** *(optional)*: Browser-based inspection interface.

---

## 6. Step-by-Step Request Flow: What Happens When You Create a Pod?

Understanding this 6-step flow turns disconnected component names into one clear mental model (and directly answers a classic DevOps interview question):

![Kubernetes Pod Creation Request Flow Steps 1 to 6](./images/03-pod-creation-request-flow.jpeg)

1. **`User → API Server`:** You run `kubectl apply -f deployment.yaml`. `kubectl` sends an authenticated HTTPS REST request to `kube-apiserver`.
2. **`API Server → etcd`:** `kube-apiserver` runs **Authentication → Authorization (RBAC) → Admission Control**, validates the YAML schema, and persists the desired object in `etcd`.
3. **`Controller Manager`:** Controllers (e.g., Deployment → ReplicaSet Controller) watching `kube-apiserver` notice *desired Pods (3) ≠ actual Pods (0)* and ask `kube-apiserver` to create 3 Pod objects with no `nodeName` assigned yet.
4. **`kube-scheduler`:** Notices the unassigned (`Pending`) Pods, filters and scores healthy Worker Nodes (CPU/RAM requests, affinities, taints), and writes the chosen `nodeName` binding back through `kube-apiserver` → `etcd`.
5. **`kubelet + Container Runtime`:** The `kubelet` on the selected Worker Node sees a Pod assigned to its node, pulls the image via the CRI runtime (`containerd`/`CRI-O`), sets up Pod networking (calling the **CNI** plugin for a Pod IP), and starts the container(s).
6. **`kube-proxy + Status Reporting`:** `kube-proxy` updates node rules so Services route traffic to the new Pod IP, while `kubelet` reports the Pod phase as `Running` (and `Ready` once readiness probes pass) back to `kube-apiserver` → `etcd`.

---

## 7. Missing Concepts & Important Clarifications

![Cloud Controller Manager and Worker Node Evolution](./images/04-ccm-and-worker-networking.jpeg)

### A. Four Subtle Clarifications vs. Introductory Tutorials
1. **`dockershim` wasn't Docker's own runtime:** Under the hood, Docker Engine uses `containerd` + `runc`. `dockershim` was a *Kubernetes* compatibility layer inside `kubelet` that was deprecated in **v1.20** and removed in **v1.24 (2022)**. If you specifically need Docker Engine as a node runtime, Mirantis/Docker maintain **`cri-dockerd`**—otherwise clusters use **`containerd`** or **`CRI-O`** directly. Docker-built **OCI images** work identically on all of them.
2. **Who decides Pod placement?** `kube-scheduler`—*not* `kube-apiserver`—chooses the Worker Node. `kube-apiserver` simply mediates and stores the binding written by `kube-scheduler`.
3. **Who assigns Pod IP addresses?** **CNI plugins** (Calico, Cilium, Flannel)—*not* `kube-proxy`—allocate Pod IPs and route Pod-to-Pod traffic. `kube-proxy` handles **Service** virtual IP routing and load balancing.
4. **How Cloud Controller Manager (CCM) is built today:** Providers no longer merge cloud-specific code into the core Kubernetes repository. Instead, they ship **out-of-tree** CCM binaries implementing `cloudprovider.Interface` (covering Node, Route, and Service controllers), allowing cloud integrations to evolve independently of Kubernetes releases.

### B. `kube-proxy` Backend Evolution (Up to Kubernetes v1.38)
* **`iptables` (legacy default):** Simple firewall API, but checks Service rules linearly (`O(n)`), hurting latency in large clusters with thousands of Services.
* **`nftables` (GA since v1.33):** Uses kernel verdict maps for roughly **`O(1)`** packet lookups, drastically reducing CPU usage and tail latency at scale.
* **`IPVS` (deprecated):** Being phased out under `KEP-5495`, with default removal planned for **Kubernetes v1.40**.
* **Current release note (Dec 2026):** Latest stable release is **Kubernetes v1.38.0** (released Dec 16, 2026), with **v1.35–v1.38** in active support.

### C. Static Pods (How `kubeadm` Bootstraps the Control Plane)
Ever wondered how `kube-apiserver` runs on a Control Plane node *before* the cluster exists? On `kubeadm` clusters, Control Plane components run as **Static Pods**—YAML manifests placed directly in `/etc/kubernetes/manifests/` on the Master node that the local `kubelet` starts and restarts automatically, even without talking to `kube-apiserver` first!

### D. Useful Hands-On Commands to Inspect Architecture
Once you have a local cluster (`kind` / `minikube` / `kubeadm`), run these to *see* the components live:

```bash
# View cluster nodes and their container runtime versions
kubectl get nodes -o wide

# Inspect Control Plane and add-on Pods in kube-system
kubectl get pods -n kube-system

# Check API Server connectivity and health endpoints
kubectl get --raw='/readyz?verbose'

# Explore component API versions supported by your cluster
kubectl api-resources | head -n 20
```

### E. Control Plane Outage Behavior
If the **Control Plane** goes down temporarily, existing Pods on healthy Worker Nodes generally **keep serving traffic**—you just cannot create, scale, reschedule, or update resources until the Control Plane recovers.

---

## 8. Summary Comparison Table

| Aspect | Control Plane | Data Plane (Worker Node) |
|---|---|---|
| **Primary role** | Orchestration, scheduling, state storage, reconciliation | Running application containers & routing traffic |
| **Core components** | `kube-apiserver`, `etcd`, `kube-scheduler`, `kube-controller-manager`, `cloud-controller-manager` | `kubelet`, `kube-proxy` (optional), Container Runtime (`containerd`/`CRI-O`) |
| **Runs user apps?** | Typically tainted (`NoSchedule`) to avoid user workloads | Yes—hosts all application Pods |
| **Failure impact** | Cannot deploy, scale, or heal new workloads; existing Pods usually keep running | Pods on the failed node stop and get rescheduled elsewhere (if managed by Deployment/ReplicaSet) |
| **On-prem difference** | Omits `cloud-controller-manager` | Same core components (+ on-prem LoadBalancer tool like MetalLB if needed) |

---

## 9. Quick Glossary for Fast Revision

| Term | Plain-Language Meaning |
|---|---|
| **`kube-apiserver`** | Central REST API front door for all `kubectl` and internal component traffic. |
| **`etcd`** | Key-value database storing the cluster's single source of truth. |
| **Raft / Quorum** | Consensus protocol ensuring `etcd` stays consistent; needs `(N/2)+1` healthy nodes (use 3 or 5). |
| **`kube-scheduler`** | Picks the optimal Worker Node for unscheduled Pods. |
| **`kube-controller-manager`** | Runs control loops keeping actual state matched to desired state. |
| **`cloud-controller-manager`** | Out-of-tree cloud integration plugin for LoadBalancers, Nodes, and Routes. |
| **`kubelet`** | Per-node agent starting Pods, running probes, and reporting status. |
| **`kube-proxy`** | Per-node Service traffic forwarder (`iptables`, `nftables`, or replaced by eBPF). |
| **CNI (Container Network Interface)** | Plugin (Calico, Cilium, Flannel) assigning Pod IPs and Pod-to-Pod routing. |
| **CRI (Container Runtime Interface)** | Standard API letting `kubelet` talk to runtimes like `containerd` or `CRI-O`. |
| **Static Pod** | Pod managed directly by a node's `kubelet` from local manifests (e.g., `/etc/kubernetes/manifests/`). |
| **CoreDNS** | Cluster add-on providing DNS name resolution for Kubernetes Services. |

---

## 10. Day-02 Interview Questions & Answers

1. **Walk me through what happens when you run `kubectl apply -f pod.yaml`.**  
   `kubectl` hits `kube-apiserver` (auth, RBAC, admission, validation), which stores the spec in `etcd`. `kube-scheduler` watches for unscheduled Pods, scores nodes, and writes the binding back through `kube-apiserver`. The target node's `kubelet` notices the assignment, calls the CRI runtime (`containerd`) + CNI plugin to create the Pod and attach its IP, updates probes, and reports `Running` back to `kube-apiserver`.
2. **Which component talks directly to `etcd`?**  
   Only **`kube-apiserver`**. Every other component (`kube-scheduler`, `kube-controller-manager`, `kubelet`, `kubectl`) reads and writes state exclusively through the API Server.
3. **What is the difference between a CNI plugin and `kube-proxy`?**  
   The **CNI plugin** handles Pod-level networking (assigning Pod IPs and enabling Pod-to-Pod reachability across nodes). **`kube-proxy`** implements **Service** abstractions (virtual ClusterIP/NodePort forwarding and basic load balancing across Pod endpoints using `iptables` or `nftables`).
4. **Why do you deploy 3 or 5 `etcd` nodes instead of 2 or 4?**  
   Because `etcd` uses Raft consensus requiring a strict majority (`floor(N/2)+1`). Odd counts maximize fault tolerance per node added (4 nodes give no more failure tolerance than 3).
5. **What happens to running apps if the Control Plane crashes?**  
   Healthy Pods already running on Worker Nodes generally continue serving traffic, because the Data Plane runs independently. However, scaling, rolling updates, rescheduling failed Pods, and `kubectl` operations pause until the Control Plane recovers.

---

## 11. Revision Checklist, Assignment & Day-03 Preview

- [ ] Can draw the **Control Plane (5)** and **Data Plane (3)** components from memory.
- [ ] Can trace all **6 steps** of Pod creation without mixing up `kube-apiserver` and `kube-scheduler`.
- [ ] Know the exact split between **CNI** (Pod IPs) vs. **`kube-proxy`** (Services / `iptables` vs. `nftables`).
- [ ] Understand why **`dockershim`** was removed (v1.24) and what **CRI** + **Static Pods** do.
- [ ] Completed the video's assignment: commit diagrams + notes to GitHub (and share a brief write-up on LinkedIn if building in public).

### Next Up (Day 03 Preview)
* **Kubernetes Pods** in depth (single vs. multi-container Pods, sidecars, YAML anatomy, Pod lifecycle phases, and deploying your first app)

---

### TL;DR

* Kubernetes divides work into the **Control Plane** (decisions/state) and **Data Plane** (running Pods on Worker Nodes).
* **`kube-apiserver`** is the sole gateway to **`etcd`**, while **`kube-scheduler`** selects nodes and **`kube-controller-manager`** continuously reconciles desired vs. actual state.
* Every Worker Node runs **`kubelet`**, a **CRI container runtime** (`containerd`/`CRI-O`, not removed `dockershim`), and usually **`kube-proxy`** (plus a **CNI** plugin for Pod IPs).
* **`cloud-controller-manager`** runs out-of-tree only when integrating with cloud APIs (EKS/AKS/GKE); on-prem clusters omit it.
* **`nftables`** mode in `kube-proxy` (GA since v1.33) brings `O(1)` Service routing over `iptables`, while `IPVS` is deprecated ahead of v1.40.
