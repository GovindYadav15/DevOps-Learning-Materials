# Day 06 — Kubernetes Services (Discovery, Load Balancing & Exposure)

> **Study Series:** Day-wise Kubernetes Learning & Revision Notes  
> **Primary Source:** [Day-35 | Everything About Kubernetes Services — Abhishek.Veeramalla](http://www.youtube.com/watch?v=xY6Ic7Igzck) (34m 37s)  
> **Focus:** Why ephemeral Pod IPs need Services, label-based discovery with `EndpointSlice`, `ClusterIP` vs. `NodePort` vs. `LoadBalancer` (plus `Headless` & `ExternalName`), port mappings, CoreDNS FQDNs, ready-to-run YAML manifests, and production gotchas missing from theory-only intros.

---

## Table of Contents

1. [Why Kubernetes Needs Services (The 3 Core Problems)](#1-why-kubernetes-needs-services-the-3-core-problems)
2. [How Service Discovery Works (`labels`, `selector`, `EndpointSlice`, `kube-proxy`)](#2-how-service-discovery-works)
3. [Service Types & Nested Exposure Architecture](#3-service-types--nested-exposure-architecture)
4. [Port Mapping (`port` vs. `targetPort` vs. `nodePort`) & CoreDNS Naming](#4-port-mapping--coredns-naming)
5. [Copy-Paste YAML Manifests (`ClusterIP`, `NodePort`, `LoadBalancer`, `Headless`, `ExternalName`)](#5-copy-paste-yaml-manifests)
6. [Hands-On Commands: Expose, Inspect & Debug Services](#6-hands-on-commands-expose-inspect--debug-services)
7. [Missing Concepts & Important Technical Clarifications](#7-missing-concepts--important-technical-clarifications)
8. [Summary Comparison Table (All 5 Service Variants)](#8-summary-comparison-table)
9. [Quick Glossary for Fast Revision](#9-quick-glossary-for-fast-revision)
10. [Day-06 Interview Questions & Answers](#10-day-06-interview-questions--answers)
11. [Revision Checklist & Day-07 Preview](#11-revision-checklist--day-07-preview)

---

## 1. Why Kubernetes Needs Services (The 3 Core Problems)

Pods are **ephemeral**. Every time a Deployment heals, restarts, or scales a Pod, the replacement gets a **new IP address**. Hardcoding Pod IPs fails quickly at scale.

![Why Kubernetes Needs Services (Ephemeral Pod IPs)](./images/01-why-k8s-services-ephemeral-ips.jpeg)

A **Kubernetes Service (`kind: Service`, short name `svc`)** solves three core problems simultaneously:
1. **Load Balancing:** Exposes one stable virtual IP and DNS hostname across many replicas so clients hit one endpoint while traffic spreads across healthy Pods.
2. **Service Discovery:** Tracks Pods dynamically via **labels and selectors** instead of fragile IP lists, automatically picking up replacements and newly scaled replicas.
3. **External / Controlled Exposure:** Controls *who* can reach an application—internal cluster only (`ClusterIP`), node/VPC network (`NodePort`), or public internet (`LoadBalancer`).

---

## 2. How Service Discovery Works

A common misconception is that a Service "object" is a running proxy server passing packets. In reality, a Service is a **virtual configuration object** backed by two moving parts:

![Service Discovery Using Labels, Selectors & EndpointSlices](./images/02-service-discovery-labels-selectors.jpeg)

1. **`EndpointSlice` Controller (Control Plane):** Watches all Pods matching `spec.selector` (for example, `app: payment`). When a Pod becomes **Ready** (passes `readinessProbe`), its IP and port are added to an **`EndpointSlice`** object; when it terminates or fails readiness, it is removed. *(Legacy `Endpoints` objects worked similarly but are deprecated in favor of `EndpointSlice` for much better scalability at thousands of Pods.)*
2. **`kube-proxy` (Data Plane on every Worker Node):** Watches Services and `EndpointSlices` via `kube-apiserver` and programs kernel forwarding rules (`iptables`, `nftables` GA since v1.33, or deprecated `IPVS`—or eBPF in tools like Cilium) so packets sent to the Service's virtual IP get load-balanced directly to a healthy Pod IP.

> **Key insight:** If a Pod is `Running` but fails its **`readinessProbe`**, Kubernetes removes it from the active `EndpointSlice` so traffic stops reaching it until it recovers—without necessarily restarting the Pod.

---

## 3. Service Types & Nested Exposure Architecture

Notice how Kubernetes Service types **nest inside one another**: a `NodePort` automatically allocates a `ClusterIP`, and a `LoadBalancer` typically builds on top of both `NodePort` and `ClusterIP`.

![Kubernetes Service Types: Exposure & Traffic Flow](./images/03-k8s-service-types-compared.jpeg)

* **`ClusterIP` (default):** Assigns an internal-only virtual IP reachable strictly within the cluster network. Best for internal microservices (e.g., `auth`, `payments`, `redis`).
* **`NodePort`:** Opens a static port (default range **`30000–32767`**) on **every Worker Node** in the cluster, forwarding requests to the Service's `ClusterIP` and Pods.
  * *Security caveat:* Whether `NodePort` is "org-only" or internet-reachable depends entirely on whether your Worker Nodes have public IPs and firewall/security-group rules allowing `30000–32767`. Place production nodes in private subnets!
* **`LoadBalancer`:** Triggers the **Cloud Controller Manager (`CCM`)** on AWS/GCP/Azure to provision a managed cloud load balancer (e.g., AWS NLB/CLB) with an external IP/DNS forwarding into your cluster.

---

## 4. Port Mapping & CoreDNS Naming

Confusing `port`, `targetPort`, and `nodePort` is one of the most common early Kubernetes bugs.

![Service Ports & CoreDNS Naming Anatomy](./images/04-service-ports-and-dns-anatomy.jpeg)

### Port Fields Explained
| Field | Where It Lives | Meaning |
|---|---|---|
| **`nodePort`** | Worker Node OS (`30000–32767`) | External port opened on every node (only for `NodePort` / `LoadBalancer`). Auto-assigned if omitted. |
| **`port`** | Service (`ClusterIP`) | Port exposed by the Service itself inside the cluster (what other Pods call). |
| **`targetPort`** | Pod / Container | Actual port the application listens on inside the container (defaults to `port` if omitted; can also reference a named `containerPort`). |

### CoreDNS Naming Format (FQDN)
When **CoreDNS** runs in the cluster (standard on modern setups), every Service automatically receives a DNS record:

```text
<service-name>.<namespace>.svc.cluster.local
```

* **Full FQDN:** `http://payment.default.svc.cluster.local:80`
* **Cross-namespace shortcut:** `http://payment.billing.svc` (works from any namespace)
* **Same-namespace shortcut:** `http://payment:80`

*(Kubernetes also injects `<SERVICE>_SERVICE_HOST` environment variables into newly created Pods for Services that already existed before Pod startup, but **CoreDNS is strongly preferred** because env vars do not update for Services created later.)*

---

## 5. Copy-Paste YAML Manifests

Since Day-35 covers theory only, keep these starter manifests ready for hands-on testing with your Day-05 Deployment:

### A. `ClusterIP` (Default Internal Service)
```yaml
apiVersion: v1
kind: Service
metadata:
  name: payment
  namespace: default
spec:
  type: ClusterIP               # Optional (ClusterIP is the default)
  selector:
    app: payment                # Matches Pod metadata.labels
  ports:
    - name: http
      protocol: TCP
      port: 80                  # Service port (clients call http://payment:80)
      targetPort: 8080          # Container port inside the Pod
```

### B. `NodePort` (Node IP Exposure)
```yaml
apiVersion: v1
kind: Service
metadata:
  name: payment-nodeport
spec:
  type: NodePort
  selector:
    app: payment
  ports:
    - name: http
      port: 80
      targetPort: 8080
      nodePort: 30080           # Optional (must be in 30000-32767 unless cluster range is customized)
```

### C. `LoadBalancer` (Cloud Provider External Exposure)
```yaml
apiVersion: v1
kind: Service
metadata:
  name: payment-lb
spec:
  type: LoadBalancer
  externalTrafficPolicy: Cluster  # Use 'Local' to preserve client source IP & avoid extra node hops
  selector:
    app: payment
  ports:
    - name: http
      port: 80
      targetPort: 8080
```

### D. `Headless` & `ExternalName` (Two Bonus Variants)
```yaml
# 1. Headless Service (clusterIP: None) — returns individual Pod IPs in DNS (ideal for StatefulSets like PostgreSQL/Kafka)
apiVersion: v1
kind: Service
metadata:
  name: postgres-headless
spec:
  clusterIP: None
  selector:
    app: postgres
  ports:
    - port: 5432
      targetPort: 5432
---
# 2. ExternalName Service — maps an in-cluster Service name to an external DNS CNAME (no selector, no proxy)
apiVersion: v1
kind: Service
metadata:
  name: legacy-db
spec:
  type: ExternalName
  externalName: db.example.com
```

---

## 6. Hands-On Commands: Expose, Inspect & Debug Services

```bash
# Quick imperative command to expose an existing Deployment:
kubectl expose deployment nginx-deploy --name=web-svc --port=80 --target-port=80 --type=ClusterIP

# Inspect Services and verify backing Pod IPs via EndpointSlices (modern) & Endpoints (legacy):
kubectl get svc -o wide
kubectl get endpointslices -l kubernetes.io/service-name=web-svc
kubectl describe svc web-svc

# Test ClusterIP DNS resolution from a temporary debug Pod inside the cluster:
kubectl run net-debug --image=busybox:1.36 --rm -it --restart=Never -- sh
# Inside busybox shell:
#   nslookup web-svc.default.svc.cluster.local
#   wget -qO- http://web-svc:80

# Reach a NodePort or LoadBalancer Service locally on Minikube:
minikube service web-svc --url     # Opens/prints URL for NodePort on Minikube
minikube tunnel                    # Run in a separate terminal to simulate LoadBalancer IPs locally!
```

> **Quick troubleshooting rule:** If `kubectl get endpointslices` shows **`<none>` / empty addresses**, your Service's `spec.selector` does **not** match any **Ready** Pod's `metadata.labels`—check for typos or failing `readinessProbe`s!

---

## 7. Missing Concepts & Important Technical Clarifications

1. **`Service` doesn't route packets—`EndpointSlice` + `kube-proxy` do:**
   * A Service YAML just stores metadata in `etcd`. Actual forwarding happens via node-level rules written by `kube-proxy` (or eBPF dataplanes like Cilium) reading `EndpointSlice` records.
2. **Service `LoadBalancer` locally (`minikube tunnel` & `MetalLB`):**
   * On Minikube, `EXTERNAL-IP` stays `<pending>` until you run **`minikube tunnel`**. On bare-metal / on-premise / `kind` clusters without a cloud provider, teams install **`MetalLB`** (or Cilium LB IPAM) to hand out local `LoadBalancer` IPs.
3. **Why you don't create 50 separate `LoadBalancer` Services in production:**
   * Each `LoadBalancer` Service typically provisions a separate billable cloud load balancer (e.g., AWS NLB/CLB) and handles only Layer 4 (TCP/UDP) routing—no HTTP host/path rules (`/api` vs. `/shop`) or TLS termination. Production clusters usually put **one Ingress Controller or Gateway API controller** (Day 07) in front of many internal `ClusterIP` Services!
4. **Extra production knobs worth knowing:**
   * **`sessionAffinity`:** Defaults to `None` (distributes requests across Pods). Setting `ClientIP` sends repeat requests from the same client IP to the same Pod (`sticky sessions`).
   * **`externalTrafficPolicy`:** Defaults to `Cluster` (can hop across nodes, hides real client source IP via SNAT). Setting `Local` preserves client source IP and only sends traffic to nodes hosting local Ready Pods (risk: uneven balance if replicas aren't spread evenly).
5. **Multi-port Services & `targetPort` names:**
   * A Service can expose multiple ports (e.g., `80` HTTP + `443` HTTPS or `9090` metrics)—just give **every** port entry a unique `name` field.
6. **Selector-less Services (Manual `EndpointSlice`):**
   * If you omit `spec.selector` (for migrating legacy VMs/external databases by IP), you can create matching `EndpointSlice` objects manually so in-cluster apps still use a stable Kubernetes Service name.

---

## 8. Summary Comparison Table

| Service Type | Virtual ClusterIP? | Node Port Opened? | External Reachability | Typical Use Case |
|---|---|---|---|---|
| **`ClusterIP`** *(default)* | Yes | No | Inside cluster only | Internal microservices & DB clients |
| **`NodePort`** | Yes | Yes (`30000–32767`) | Via Worker Node IP (if firewall allows) | Dev/testing, VPC access, base layer for LBs |
| **`LoadBalancer`** | Yes | Yes (usually) | Public/private cloud LB IP/DNS | Single L4 external endpoint or Ingress entry |
| **`Headless`** (`clusterIP: None`) | No | No | Inside cluster only (Pod IPs via DNS) | `StatefulSet`s (PostgreSQL, Kafka, peer discovery) |
| **`ExternalName`** | No (CNAME only) | No | Redirects to external hostname | Aliasing external SaaS/RDS endpoints cleanly |

---

## 9. Quick Glossary for Fast Revision

| Term | Plain-Language Meaning |
|---|---|
| **Service (`svc`)** | Stable networking endpoint fronting ephemeral Pods via virtual IP and DNS. |
| **`EndpointSlice`** | Modern, scalable Kubernetes object holding healthy backend Pod IPs/ports for a Service. |
| **`kube-proxy`** | Per-node networking component writing routing rules (`iptables`/`nftables`) for Services. |
| **CoreDNS FQDN** | Full cluster DNS name: `<svc>.<namespace>.svc.cluster.local`. |
| **`port` / `targetPort` / `nodePort`** | Service port / container listening port / Worker Node external port (`30000–32767`). |
| **`ClusterIP`** | Default internal-only virtual IP assigned to a Service. |
| **`NodePort`** | Exposes a Service on a static port across every Worker Node. |
| **`LoadBalancer`** | Provisions a cloud provider load balancer via Cloud Controller Manager (or MetalLB on-prem). |
| **Headless Service** | Service with `clusterIP: None` returning direct Pod IPs in DNS for stateful peer discovery. |
| **`ExternalName`** | DNS CNAME alias mapping an internal Service name to an external hostname. |
| **`minikube tunnel` / `MetalLB`** | Tools that make `LoadBalancer` Services receive usable IPs locally or on bare metal. |
| **`externalTrafficPolicy: Local`** | Keeps traffic on the receiving node and preserves the real client source IP. |

---

## 10. Day-06 Interview Questions & Answers

1. **Why do you need a Kubernetes Service when Deployments already handle auto-healing?**  
   Pods are ephemeral and receive **new IPs** every time they restart or scale. A Service provides a stable virtual IP, CoreDNS hostname, label-based Service Discovery, and basic load balancing so clients never depend on transient Pod IPs.
2. **A Service exists, but curling its `ClusterIP` times out or returns connection refused. How do you debug it?**  
   Check `kubectl get endpointslices -l kubernetes.io/service-name=<svc>`. If empty, verify `spec.selector` matches Pod `metadata.labels` and check if Pods pass `readinessProbe`. Next verify `targetPort` matches the port the container process actually listens on (and check `NetworkPolicy` rules).
3. **Explain `port`, `targetPort`, and `nodePort` with an example.**  
   If an app listens on port `8080` inside its container (`targetPort: 8080`), other Pods call the Service on `port: 80`, and external VPC callers hit `<worker-node-ip>:30080` (`nodePort: 30080`).
4. **What is the difference between `ClusterIP`, `NodePort`, `LoadBalancer`, and `Headless` Services?**  
   `ClusterIP` is internal-only with one VIP; `NodePort` opens a static port (`30000–32767`) on every node; `LoadBalancer` provisions an external cloud LB via CCM; `Headless` (`clusterIP: None`) omits the VIP and returns individual Pod IPs in DNS for StatefulSets.
5. **Why shouldn't you expose 20 HTTP microservices using 20 separate `LoadBalancer` Services?**  
   Each `LoadBalancer` Service typically spins up a separate billable cloud load balancer and operates at Layer 4 without native HTTP path/host routing or TLS termination. It is usually cheaper and cleaner to use one **Ingress / Gateway** fronting 20 internal `ClusterIP` Services.

---

## 11. Revision Checklist & Day-07 Preview

- [ ] Can explain the **3 problems Services solve** (load balancing, discovery, exposure).
- [ ] Understand how **`labels` + `selector` → `EndpointSlice` → `kube-proxy`** keeps routing accurate across restarts.
- [ ] Remember the default **`NodePort` range (`30000–32767`)** and how `LoadBalancer` nests `NodePort` → `ClusterIP` → `Pods`.
- [ ] Can distinguish **`port` vs. `targetPort` vs. `nodePort`** and recall **`<svc>.<ns>.svc.cluster.local`**.
- [ ] Know when to use **`Headless` (`clusterIP: None`)** and **`ExternalName`**, plus **`minikube tunnel` / `MetalLB`** for non-cloud clusters.
- [ ] Ready to debug empty `EndpointSlices` and move beyond Layer 4 Services into HTTP routing.

### Next Up (Day 07 Preview)
* **Hands-On Services Demo & Kubernetes Ingress / Gateway API** (routing hostnames and paths like `/api` and `/shop` with TLS termination through a single entry point)

---

### TL;DR

* A **Kubernetes Service (`svc`)** solves three Deployment gaps: **ephemeral Pod IPs** (stable VIP + load balancing), **dynamic Service Discovery** (`labels`/`selector` → **`EndpointSlice`** → **`kube-proxy`**), and **controlled exposure**.
* The 3 core types nest together: **`ClusterIP`** (default internal), **`NodePort`** (`30000–32767` on every node), and **`LoadBalancer`** (cloud LB via **CCM**; use **`minikube tunnel`** or **`MetalLB`** locally/on-prem).
* Two bonus types matter in production: **`Headless`** (`clusterIP: None` for StatefulSets) and **`ExternalName`** (DNS CNAME alias).
* Know your ports (**`nodePort`** on nodes → **`port`** on Service → **`targetPort`** on container) and CoreDNS FQDN (**`<svc>.<ns>.svc.cluster.local`**).
* For many HTTP apps, pair one **Ingress / Gateway** with internal **`ClusterIP`** Services rather than paying for dozens of `LoadBalancer` Services.
