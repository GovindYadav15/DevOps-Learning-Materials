# Day 01 — Introduction to Kubernetes

> **Study Series:** Day-wise Kubernetes Learning & Revision Notes  
> **Primary Source:** [Day-30 | Kubernetes Is Easy | Introduction to Kubernetes — Abhishek.Veeramalla](http://www.youtube.com/watch?v=dfxrdoEQe00) (35m 13s)  
> **Focus:** Why Kubernetes exists, Docker vs. Kubernetes, container fundamentals, core architecture preview, and key gaps/concepts often skipped on Day 1.

---

## Table of Contents

1. [Why Learn Kubernetes? (Context & Origin)](#1-why-learn-kubernetes-context--origin)
2. [Prerequisites: Containers vs. VMs & Linux Under the Hood](#2-prerequisites-containers-vs-vms--linux-under-the-hood)
3. [Docker vs. Kubernetes: The Core Distinction](#3-docker-vs-kubernetes-the-core-distinction)
4. [The 4 Core Problems with Standalone Docker (and How K8s Solves Them)](#4-the-4-core-problems-with-standalone-docker-and-how-k8s-solves-them)
5. [Bonus Deep-Dive: Missing Day-1 Concepts You Should Know](#5-bonus-deep-dive-missing-day-1-concepts-you-should-know)
6. [High-Level Kubernetes Architecture Overview](#6-high-level-kubernetes-architecture-overview)
7. [Reality Check: Is Kubernetes Complete Out of the Box?](#7-reality-check-is-kubernetes-complete-out-of-the-box)
8. [Local Practice vs. Managed Kubernetes](#8-local-practice-vs-managed-kubernetes)
9. [Quick Glossary for Fast Revision](#9-quick-glossary-for-fast-revision)
10. [Day-1 Interview Questions & Answers](#10-day-1-interview-questions--answers)
11. [Day-1 Revision Checklist & Next Steps](#11-day-1-revision-checklist--next-steps)

---

## 1. Why Learn Kubernetes? (Context & Origin)

* **The career angle:** Many DevOps tutorials focus primarily on CI/CD pipelines. While CI/CD is essential, roles focused only on pipelines often map closer to **build-and-release engineering**. For broader, long-term DevOps and platform engineering roles, Kubernetes appears in most modern job descriptions because of the widespread shift toward **microservices**.
* **Mindset:** Kubernetes feels intimidating when you jump straight into YAML and CLI commands. Understanding *why* it exists first makes the rest of the ecosystem significantly easier to reason about.
* **Name & shorthand (`K8s`):** *Kubernetes* comes from the Greek word for "helmsman" or "pilot" (steering a ship of containers). **`K8s`** is a numeronym: `K` + **8 letters** (`ubernete`) + `s`.
* **Brief origin story:**
  * Google internally ran container workloads at massive scale using systems called **Borg** (and later **Omega**).
  * In **2014**, Google open-sourced **Kubernetes** based on lessons learned from Borg.
  * In **2015**, Google donated Kubernetes to the **Cloud Native Computing Foundation (CNCF)**, where a large open-source community continues developing it.

---

## 2. Prerequisites: Containers vs. VMs & Linux Under the Hood

Before studying Kubernetes objects, focus on **container concepts** rather than memorizing Docker commands.

![Bare Metal vs Virtual Machines vs Containers](./images/01-baremetal-vm-containers.jpeg)

### How Deployments Evolved

| Model | How It Works | Tradeoffs |
|---|---|---|
| **Traditional (Bare Metal)** | Multiple apps share a single OS directly on physical hardware. | Poor resource isolation; one app can consume resources or break shared libraries used by another. |
| **Virtual Machines (VMs)** | A **hypervisor** splits hardware into virtual servers, each booting its own full **Guest OS**. | Strong hardware-level isolation and mature security tooling, but heavier footprint (GBs of disk/RAM per VM, slower startup). |
| **Containers** | Apps share the **Host OS kernel** via a container runtime, bundling only the app and its dependencies. | Lightweight (MBs, fast startup in seconds) and portable across laptops, servers, and clouds, with process-level isolation. |

### Linux Features That Make Containers Work (Bonus)
Containers are not magic mini-VMs—they are regular Linux processes isolated using kernel features:
1. **Namespaces (What a container can *see*):** Isolate process IDs (`PID`), network interfaces/ports (`NET`), filesystem mount points (`MNT`), hostnames (`UTS`), inter-process communication (`IPC`), and user IDs (`USER`).
2. **cgroups / Control Groups (What a container can *use*):** Limit and meter CPU, memory, disk I/O, and network usage so one container does not starve others.
3. **Union Filesystems (e.g., `overlayfs`):** Stack read-only image layers cleanly with a thin writable container layer on top, keeping images compact and fast to ship.
4. **Security basics to remember:** Use **multi-stage builds** (exclude compilers/build tools from the final image), **distroless** or minimal base images (reduce attack surface), and run processes as a **non-root user**.

---

## 3. Docker vs. Kubernetes: The Core Distinction

* **Textbook one-liner:**
  * **Docker** is a **container platform** focused on building, packaging, running, and managing the lifecycle of containers (via the Docker Engine and CLI).
  * **Kubernetes** is a **container orchestration platform** focused on coordinating, scheduling, scaling, networking, and healing containers across a cluster of machines.
* **Complementary, not competitors:** You typically use Docker (or similar tools like Podman/Buildah) to *build container images* during development/CI, and Kubernetes to *run and operate* those containerized apps reliably in production.

---

## 4. The 4 Core Problems with Standalone Docker (and How K8s Solves Them)

![Standalone Docker Single Host vs Kubernetes Multi-Node Cluster](./images/02-docker-vs-kubernetes-cluster.jpeg)

### Problem 1: Single-Host Limitation & "Noisy Neighbors"
* **The problem:** Containers are **ephemeral** (short-lived and prone to restarting or crashing). Standalone Docker operates inside the boundary of **one host** (e.g., a laptop or a single EC2 VM).
  * Imagine 100 unrelated containers running on one host. If **Container 1** suddenly spikes in memory usage (without strict memory limits), the **Linux OOM (Out-of-Memory) Killer** scores running processes and terminates one to save the OS kernel—potentially killing **Container 100**, even though Container 100 did nothing wrong.
  * If that single host crashes, all 100 containers go down together.
* **How Kubernetes solves it:** Kubernetes runs as a **multi-node cluster** (Control Plane + multiple Worker Nodes). Single-node clusters (like Minikube) are mainly for local learning. If a node runs low on resources or fails, Kubernetes isolates workloads across machines and reschedules affected **Pods** onto healthy nodes.

---

![Kubernetes Auto-Scaling, Load Balancing, and Auto-Healing](./images/03-autoscaling-loadbalancing-autohealing.jpeg)

### Problem 2: No Native Auto-Healing
* **The problem:** In standalone Docker, if a container crashes, stops, or gets killed (without manually configuring basic restart policies on a single host), it stays down until a human notices—often after checking `docker ps` or receiving customer complaints. At enterprise scale (thousands or tens of thousands of containers), manual monitoring is impractical.
* **How Kubernetes solves it:** You declare your **desired state** (e.g., *"keep 3 healthy copies running"*). When a Pod fails or goes unhealthy, Kubernetes control-plane components detect the mismatch and automatically spin up a replacement Pod—often routing traffic smoothly to healthy instances before users notice (though heavy startup apps can still experience brief impact if configured poorly).

### Problem 3: No Built-In Auto-Scaling or Integrated Load Balancing
* **The problem:** Suppose a single 4 CPU / 4 GB RAM host serves 10,000 regular users. During a festival sale or a major streaming premiere (like a blockbuster Netflix release), traffic surges to 100,000 or 1 million users.
  * Standalone Docker does not automatically spin up extra replicas when load spikes or shrink them back down afterward to save money.
  * Even if you manually spin up 10 containers, you cannot tell users to visit different IPs (`172.16.3.4`, `172.16.3.5`, etc.). Users hit one domain (e.g., `netflix.com`), so you need a **load balancer** to distribute traffic across all healthy containers.
* **How Kubernetes solves it:**
  * **Manual scaling:** Update the `replicas` count in a declarative YAML manifest (via a **Deployment** / **ReplicaSet**, the modern replacement for legacy *Replication Controllers*).
  * **Automatic scaling:** Attach a **Horizontal Pod Autoscaler (HPA)**—for example, *"if average CPU crosses 80%, add more Pods up to 10"*—so capacity tracks demand automatically.
  * **Load balancing:** Kubernetes **Services** assign a stable virtual IP/DNS name and distribute traffic across matching Pods via `kube-proxy` (and external cloud load balancers or Ingress Controllers handle incoming public traffic).

### Problem 4: Minimalistic Platform (Lacks Enterprise Features by Default)
* **The problem:** Standalone Docker is great for local development or small projects, but large enterprises (e.g., e-commerce or banking platforms) need more than just running containers: **load balancers, firewalls, API gateways, IP allow/block lists, DDoS protection, RBAC/access control, logging, and secrets management**. Standalone Docker does not bundle these enterprise capabilities by default, which is why bare Docker Engine is rarely used alone for large-scale production orchestration.
* **How Kubernetes solves it:** Designed from day one for distributed enterprise environments (inspired by Google Borg) and backed by a pluggable ecosystem supporting RBAC, NetworkPolicies (pod-level firewalls), Ingress/Gateway APIs, secrets integration, observability stacks, and service meshes.

### Summary Comparison Table

| Dimension | Standalone Docker | Kubernetes |
|---|---|---|
| **Primary Role** | Container platform (build & run single containers) | Container orchestration platform |
| **Host Scope** | Single host | Multi-node cluster |
| **Failure Recovery** | Manual inspection/intervention (basic local flags only) | Declarative **auto-healing** & rescheduling |
| **Scaling** | Manual | **ReplicaSets / Deployments** + **HPA / VPA / Cluster Autoscaler** |
| **Load Balancing** | External manual setup required | Built-in **Services** + pluggable **Ingress / Gateway API** |
| **Enterprise Readiness** | Minimalistic (good for dev/testing) | Extensible ecosystem built for production standards |

---

## 5. Bonus Deep-Dive: Missing Day-1 Concepts You Should Know

These are critical details that make the video concepts click cleanly and prevent common beginner misconceptions:

### A. Docker vs. Container Runtime (`dockershim` Removal)
People often hear *"Kubernetes dropped Docker"* and panic. Here is what actually happened:
* Kubernetes uses the **Container Runtime Interface (CRI)** to talk to container runtimes on worker nodes.
* Historically, Kubernetes needed a translation layer called **`dockershim`** to control Docker Engine.
* In **Kubernetes v1.24 (May 2022)**, **`dockershim` was removed** to simplify maintenance. Modern Kubernetes clusters usually run lightweight CRI-compliant runtimes such as **`containerd`** or **`CRI-O`**.
* **What did NOT change:** Container images built with Docker (`Dockerfile` → **OCI-compliant image**) still run smoothly on Kubernetes! You can keep using Docker on your laptop to build and push images.

### B. Docker Swarm vs. Kubernetes
The video briefly mentions **Docker Swarm** (Docker's built-in orchestration mode):
* **Docker Swarm:** Easier and faster to set up, smaller resource footprint, tight Docker CLI integration—useful for small, simple deployments.
* **Kubernetes:** Steeper learning curve, but far richer ecosystem, auto-scaling, extensibility via CRDs, multi-cloud managed offerings (EKS/GKE/AKS), and wider industry adoption.

### C. Pod vs. Container
Kubernetes does **not** directly schedule bare containers—it wraps them in a **Pod** (the smallest deployable unit in Kubernetes).
* Usually, **1 Pod = 1 main container**.
* Sometimes a Pod holds tightly coupled helper containers (e.g., a **sidecar container** for log forwarding or TLS proxying) that share the same IP address (`localhost`), network namespace, and mounted storage volumes.

### D. Declarative vs. Imperative & The Reconciliation Loop
* **Imperative** (*"how to do it"*): Running step-by-step commands (`docker run ...`, `docker restart ...`).
* **Declarative** (*"what you want"*): Writing a **YAML** manifest describing the **desired state**. Kubernetes runs continuous **reconciliation loops** to compare **actual state** against **desired state** and close any gap.

Example Deployment YAML preview (you will learn every field in upcoming days):

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web-app
spec:
  replicas: 3                 # Desired state: always try to keep 3 Pods running
  selector:
    matchLabels:
      app: web-app
  template:
    metadata:
      labels:
        app: web-app
    spec:
      containers:
        - name: nginx
          image: nginx:1.27
          ports:
            - containerPort: 80
          resources:          # Prevents "noisy neighbor" CPU/memory starvation!
            requests:
              cpu: "100m"
              memory: "128Mi"
            limits:
              cpu: "250m"
              memory: "256Mi"
```

> **Tip:** Notice the `resources.requests` and `resources.limits` block above—that is how you prevent Problem 1's memory-hogging "noisy neighbor" scenario inside Kubernetes.

### E. Three Types of Autoscaling
1. **HPA (Horizontal Pod Autoscaler):** Adds or removes Pod replicas based on CPU/memory/custom metrics (scale *out/in*).
2. **VPA (Vertical Pod Autoscaler):** Adjusts CPU/memory requests & limits of existing Pods (scale *up/down*).
3. **Cluster Autoscaler (or Karpenter):** Adds or removes Worker Nodes (VMs) when the cluster runs out of capacity to schedule pending Pods.

### F. How Kubernetes Knows a Pod Is Healthy (Probes)
A container process might technically be *running* yet deadlocked and unable to serve requests. Kubernetes checks app health using three **probes**:
* **Startup Probe:** Waits until slow-starting apps finish booting before other checks run.
* **Liveness Probe:** Checks if the app is still alive; if it fails repeatedly, `kubelet` restarts the container.
* **Readiness Probe:** Checks if the app is ready for traffic; if it fails, Kubernetes temporarily removes the Pod from the Service load balancer without killing it.

### G. Service Types & Ingress vs. Gateway API
* **Core Service types:**
  * `ClusterIP` (default): Internal-only cluster IP for Pod-to-Pod traffic.
  * `NodePort`: Exposes the app on a static port across cluster nodes.
  * `LoadBalancer`: Provisions a cloud provider load balancer for external traffic.
* **Ingress vs. Gateway API:** **Ingress** routes HTTP/HTTPS traffic by host/path (e.g., `/api`, `/shop`) using an Ingress Controller (like NGINX or F5). The newer **Gateway API** is the evolving standard offering cleaner separation of roles and richer Layer 4/Layer 7 traffic control.

### H. Exact Role Clarification on Auto-Healing
In introductory talks, auto-healing is sometimes credited solely to the **API Server**. More precisely:
1. The **API Server** is the front door that validates requests and reads/writes cluster state to **`etcd`**.
2. A **controller** inside the **Controller Manager** (such as the ReplicaSet Controller) watches the API Server, spots that actual Pods (`2`) ≠ desired Pods (`3`), and asks the API Server to create a new Pod object.
3. The **Scheduler** picks the best Worker Node for the new Pod.
4. The **`kubelet`** on that Worker Node tells the **Container Runtime** (`containerd`) to pull the image and start the container.

### I. Stateless vs. Stateful Workloads
Stateless apps (web APIs, frontend services) are easy to scale and replace because any Pod can handle any request. **Stateful apps** (databases like PostgreSQL or Kafka) require persistent storage and stable identities, which Kubernetes handles through **PersistentVolumes (PVs)**, **PersistentVolumeClaims (PVCs)**, and **StatefulSets** (covered in later days).

---

## 6. High-Level Kubernetes Architecture Overview

![High-Level Kubernetes Cluster Architecture](./images/04-kubernetes-architecture-overview.jpeg)

### Control Plane (The "Brain")
| Component | Plain-Language Responsibility |
|---|---|
| **API Server (`kube-apiserver`)** | Central communication hub and REST API gateway; virtually every internal/external command (`kubectl`) goes through it. |
| **`etcd`** | Distributed key-value database storing the entire cluster's desired state, configs, and metadata. |
| **Scheduler (`kube-scheduler`)** | Watches for unassigned Pods and decides which Worker Node has enough resources and matches scheduling rules. |
| **Controller Manager (`kube-controller-manager`)** | Runs reconciliation loops (Node, ReplicaSet, Deployment controllers) to keep actual state aligned with desired state. |

### Worker Nodes (Where Apps Actually Run)
| Component | Plain-Language Responsibility |
|---|---|
| **`kubelet`** | Node agent talking to the API Server; ensures containers described in assigned Pods are actually running and healthy. |
| **`kube-proxy`** | Maintains network rules (`iptables` / `IPVS`) on each node so Kubernetes Services route traffic reliably to Pods. |
| **Container Runtime** | Software that pulls OCI images and runs containers (typically **`containerd`** or **`CRI-O`**). |

*(Cloud-hosted clusters also include a **Cloud Controller Manager** to integrate with cloud APIs like AWS/GCP/Azure load balancers and disks.)*

---

## 7. Reality Check: Is Kubernetes Complete Out of the Box?

**No.** Out of the box, Kubernetes gives you core orchestration primitives—not every enterprise feature pre-packaged:
* **Tradeoffs vs. VMs:** Strong tenant isolation, patching, and plugging in legacy enterprise security tools are often simpler on traditional VMs than on shared-kernel containers. That is why many enterprises adopt Kubernetes gradually rather than migrating everything overnight.
* **Built-in basics are intentionally minimal:** Default Services + `kube-proxy` handle basic load balancing (e.g., round-robin style distribution), not full enterprise WAF/DDoS/advanced routing.
* **Extensibility via CRDs:** Kubernetes lets vendors and teams extend its API using **Custom Resources (CRs)** and **Custom Resource Definitions (CRDs)**. For example:
  * **NGINX / F5 / Traefik** build **Ingress Controllers** or Gateway API implementations for advanced routing and load balancing.
  * **Prometheus** (monitoring), **Argo CD** (GitOps), **Cert-Manager** (TLS certificates), and **Istio** (service mesh) all plug cleanly into Kubernetes—many of which are **CNCF** projects alongside tools like **Podman** and **Buildpacks**.

---

## 8. Local Practice vs. Managed Kubernetes

| Environment | Examples | Best For |
|---|---|---|
| **Local Single-Node / Dev** | `minikube`, `kind` (Kubernetes in Docker), `k3d`, Docker Desktop K8s | Learning, labs, testing YAML quickly on your laptop. |
| **Self-Managed Production** | `kubeadm`, `kubespray`, `RKE2` / `k3s` | Full control, on-premise/edge clusters, deep admin practice (you manage upgrades & `etcd` backups). |
| **Cloud Managed Services** | **Amazon EKS**, **Google GKE**, **Azure AKS** | Production apps where the cloud provider manages the Control Plane while you manage workloads & node settings. |

---

## 9. Quick Glossary for Fast Revision

| Term | Plain-Language Meaning |
|---|---|
| **Microservices** | Splitting one giant app (monolith) into small, independent, deployable services. |
| **Ephemeral** | Short-lived; Pods/containers are expected to die and be replaced without manual pampering. |
| **OOM Killer** | Linux kernel mechanism that kills a process when system memory is exhausted. |
| **Namespaces & cgroups** | Linux kernel features providing container *isolation* (visibility) and *resource caps* (CPU/RAM). |
| **OCI & CRI** | Open standards for container images (**OCI**) and how Kubernetes talks to runtimes (**CRI**). |
| **Pod** | Smallest deployable Kubernetes unit; wraps one or more tightly coupled containers. |
| **Cluster** | Group of connected machines consisting of Control Plane + Worker Nodes. |
| **YAML** | Human-readable, indentation-based format used to define Kubernetes manifests declaratively. |
| **ReplicaSet** | Controller object keeping a fixed number of identical Pods running (usually managed via a **Deployment**). |
| **HPA / VPA** | Autoscalers that adjust Pod *count* (Horizontal) or Pod *CPU/RAM size* (Vertical). |
| **Service & `kube-proxy`** | Stable internal networking endpoint for Pods (`Service`) and the node component maintaining routing rules (`kube-proxy`). |
| **Liveness / Readiness / Startup Probe** | Health checks deciding whether to *restart* a container, *send traffic* to it, or *wait for boot*. |
| **CRD (Custom Resource Definition)** | Extension mechanism letting third-party tools add new native-feeling object types to Kubernetes. |
| **Ingress Controller** | Add-on (e.g., NGINX, F5) managing external HTTP/HTTPS routing into a cluster. |
| **NetworkPolicy** | Kubernetes object acting as a firewall controlling which Pods can talk to each other. |
| **CNCF** | Cloud Native Computing Foundation—the open-source body hosting Kubernetes and its ecosystem. |

---

## 10. Day-1 Interview Questions & Answers

1. **What is the difference between Docker and Kubernetes?**  
   Docker is a container platform for building and running individual containers on a single host. Kubernetes is a container orchestration platform that coordinates containers across multi-node clusters—providing auto-healing, auto-scaling, service discovery, load balancing, and enterprise extensibility.
2. **Did Kubernetes drop support for Docker?**  
   Kubernetes removed `dockershim` in v1.24, meaning it no longer talks directly to Docker Engine as a node runtime (it uses CRI runtimes like `containerd` or `CRI-O`). However, OCI images built with Docker still run normally on Kubernetes.
3. **Why can't you just use Docker in production for large apps?**  
   Standalone Docker lacks multi-node scheduling, automated cluster-wide failover, native auto-scaling + load balancing, and built-in enterprise features like pod-level firewalls, RBAC, and API gateways.
4. **How does Kubernetes achieve auto-healing?**  
   Through declarative desired state and controller reconciliation loops: if a Pod crashes or fails a liveness probe, controllers watch state via the API Server, schedule a replacement on a healthy node, and `kubelet` starts the new container automatically.
5. **What are CRDs and why do they matter?**  
   Custom Resource Definitions extend the Kubernetes API with custom object types, letting tools like Ingress Controllers, Prometheus, and Argo CD integrate directly with Kubernetes workflows (`kubectl` + YAML).

---

## 11. Day-1 Revision Checklist & Next Steps

- [ ] Can explain **Bare Metal vs. VM vs. Container** and name **Namespaces + cgroups**.
- [ ] Can walk through the **4 Docker limitations** and how Kubernetes fixes each one.
- [ ] Understand the difference between a **Container** and a **Pod**.
- [ ] Know the 4 **Control Plane** components and 3 **Worker Node** components at a high level.
- [ ] Understand what **`dockershim` removal** actually means (and doesn't mean).
- [ ] Ready to set up a local cluster (`minikube` or `kind`) and dive into **Day 02**.

### Next Up (Day 02 Preview)
* Deep dive into **Kubernetes Architecture** (Control Plane ↔ Worker Node request flow step by step)
* Setting up a local lab cluster + running first `kubectl` commands
* **Pods**, **ReplicaSets**, **Deployments**, **Services**, and **Ingress**

---

### TL;DR

* **Docker builds/runs containers; Kubernetes orchestrates them** across clusters of machines.
* Standalone Docker breaks down at scale due to **single-host limits**, **no auto-healing**, **no built-in auto-scaling/load balancing**, and **minimal enterprise features**.
* Kubernetes solves these using **multi-node clusters**, **declarative YAML reconciliation loops** (`ReplicaSets`/`Deployments`), **autoscalers** (`HPA`/`VPA`/Cluster Autoscaler), **health probes**, and **Services/Ingress**.
* Modern K8s runs **CRI runtimes (`containerd`/`CRI-O`)**, not `dockershim`—but **Docker-built OCI images still work everywhere**.
* Backed by the **CNCF**, Kubernetes is intentionally extensible via **CRDs** rather than bloated out of the box.
