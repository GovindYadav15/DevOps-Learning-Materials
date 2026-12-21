# Day 03 — Kubernetes Distributions & Managing Production Clusters with `kOps`

> **Study Series:** Day-wise Kubernetes Learning & Revision Notes  
> **Primary Source:** [Day-32 | How to Manage Hundreds of Kubernetes clusters ??? | KOPS — Abhishek.Veeramalla](http://www.youtube.com/watch?v=44Qk55E6CAA) (26m 35s)  
> **Focus:** Local dev clusters vs. production distributions, self-managed vs. cloud-managed Kubernetes, end-to-end `kOps` AWS cluster lifecycle, and missing production best practices (IAM least privilege, S3 versioning, sizing, rolling updates, and cleanup).

*(Note: The source video description contains a copy-paste typo reading "DAY-31"; the title and content cover Day-32 on distributions and `kOps`.)*

---

## Table of Contents

1. [Why Local Clusters Are Not Production-Ready](#1-why-local-clusters-are-not-production-ready)
2. [Kubernetes Distributions: Explained via Linux](#2-kubernetes-distributions-explained-via-linux)
3. [Choosing a Provisioning Tool (`kOps`, `kubeadm`, `Kubespray`, `Cluster API`, `Terraform`)](#3-choosing-a-provisioning-tool)
4. [How `kOps` Works on AWS (Architecture)](#4-how-kops-works-on-aws-architecture)
5. [Full `kOps` Cluster Lifecycle & Hands-On Commands](#5-full-kops-cluster-lifecycle--hands-on-commands)
6. [Missing Concepts & Production Pitfalls to Watch Out For](#6-missing-concepts--production-pitfalls-to-watch-out-for)
7. [Summary Comparison Table](#7-summary-comparison-table)
8. [Quick Glossary for Fast Revision](#8-quick-glossary-for-fast-revision)
9. [Day-03 Interview Questions & Answers](#9-day-03-interview-questions--answers)
10. [Revision Checklist & Day-04 Preview](#10-revision-checklist--day-04-preview)

---

## 1. Why Local Clusters Are Not Production-Ready

Tools like **`minikube`**, **`kind`** (Kubernetes IN Docker), **`k3d`**, and **`MicroK8s`** are ideal for local labs—but generally unsuitable for production traffic because:
* They usually run on a **single node** (or lightweight multi-container simulation) without real multi-AZ high availability.
* They lack dedicated production capacity planning for **`etcd`**, persistent storage, networking throughput, and failure recovery.
* They offer **no commercial SLA** or vendor support when critical incidents hit.

![Kubernetes Setup Spectrum: Dev vs. Production](./images/01-dev-vs-prod-k8s-distributions.jpeg)

> **Interview tip:** Always use local clusters for *practice*, and frame your production experience around enterprise distributions, managed services (**EKS / GKE / AKS**), or production provisioning tools (**`kOps` / `kubeadm` / `Cluster API`**).

---

## 2. Kubernetes Distributions: Explained via Linux

Just as **Red Hat**, **Ubuntu**, and **Amazon Linux** package the open-source Linux kernel with security patches, installers, and support contracts, **Kubernetes distributions** package open-source Kubernetes:

* **Vanilla / Self-Managed Kubernetes:** You deploy upstream Kubernetes directly (via `kOps`, `kubeadm`, or `kubespray`) onto VMs/EC2 or bare metal. Full flexibility and no extra control-plane management fee, **but** your team handles upgrades, `etcd` backups, security patching, and troubleshooting.
* **Enterprise Distributions:**
  * **Red Hat OpenShift:** Opinionated enterprise platform (tight security defaults, integrated CI/CD, registry, Routes). Often installed via Ansible/assisted installers and requires a commercial Red Hat subscription for production support.
  * **Rancher (SUSE):** Multi-cluster management plane that lets teams provision and govern vanilla, RKE2/K3s, and cloud-managed clusters from one UI/API.
  * **VMware Tanzu:** Enterprise platform often paired with vSphere/hybrid cloud environments.
* **Cloud-Managed Kubernetes:**
  * **Amazon EKS**, **Google GKE**, **Azure AKS:** The cloud provider runs, patches, and scales the **Control Plane** (API Server, `etcd`, Scheduler, Controller Manager) behind an SLA. You still manage applications, node sizing/scaling (or serverless modes like Fargate/Autopilot), RBAC, and add-ons.
  * **Shared Responsibility Reminder:** Running vanilla Kubernetes on **AWS EC2** means AWS generally supports *only the EC2 instance*, not Kubernetes control-plane outages. Running **Amazon EKS** extends AWS support to the managed Kubernetes control plane.

> **Important distinction:** **Docker Swarm** is a *different* container orchestrator, **not** a Kubernetes distribution.

---

## 3. Choosing a Provisioning Tool

![Choosing a Kubernetes Cluster Provisioning Tool](./images/04-cluster-management-tools-matrix.jpeg)

| Tool | Best Fit | Tradeoffs |
|---|---|---|
| **`kubeadm`** | On-prem, bare metal, learning internals, CKA exam prep | Full control, but more manual steps for infrastructure provisioning and multi-cluster upgrades. |
| **`kubespray`** | Cross-cloud & on-prem clusters using **Ansible** playbooks | Repeatable automation without AWS lock-in; slower execution than Terraform/API controllers. |
| **`kOps`** | Self-managed production clusters at scale (especially on **AWS**) | Automates VPCs, ASGs, upgrades, rolling updates, and state in S3; mostly self-managed control plane. |
| **Terraform + EKS / GKE / AKS** | Modern cloud production using Infrastructure as Code (IaC) | Offloads control-plane ops to cloud provider; clean GitOps workflows and remote state. |
| **Cluster API (`CAPI`)** | Managing *many* Kubernetes clusters declaratively ("Kubernetes managing Kubernetes") | Very scalable multi-cluster lifecycle across AWS/Azure/GCP/vSphere; steeper initial setup. |

---

## 4. How `kOps` Works on AWS (Architecture)

**`kOps`** (**K**ubernetes **Op**eration**s**) bridges the gap between manual `kubeadm` setups and cloud-managed EKS by treating cluster infrastructure declaratively and storing state centrally in **Amazon S3**.

![How kOps Provisions a Kubernetes Cluster on AWS](./images/02-kops-aws-architecture.jpeg)

Key building blocks provisioned by `kOps`:
* **S3 State Store:** Holds cluster specs, instance groups, certificates, and addon definitions so dozens or hundreds of clusters can be versioned and managed from Git/CI pipelines.
* **IAM Roles & Policies:** Grants `kOps` permission to provision AWS infrastructure (and assigns separate minimal IAM instance profiles to Control Plane and Worker nodes).
* **DNS Layer:** Either a **Route 53 Hosted Zone** (production) or **gossip-based `.k8s.local`** discovery (dev/testing, avoiding custom domain costs).
* **Auto Scaling Groups (ASGs):** Manages Control Plane nodes (e.g., 3 masters across Availability Zones for HA) and Worker node pools so terminated EC2 instances are replaced automatically.
* **EBS Volumes & Load Balancer:** Dedicated block storage (including persistent `etcd` volumes) and an AWS Load Balancer fronting the Kubernetes API Server.

---

## 5. Full `kOps` Cluster Lifecycle & Hands-On Commands

![kOps Cluster Lifecycle (Create to Delete)](./images/03-kops-cluster-lifecycle.jpeg)

> **Cost Warning:** Running `kops update cluster --yes` creates **billable AWS resources** (EC2, EBS, Load Balancers, NAT Gateways/VPC components, Route 53). Always run `kops delete cluster --yes` when finished experimenting, or use **Minikube** locally for daily labs.

### Step 1: Prerequisites (Ubuntu / Linux)
Install **Python 3** (if needed by your installer), **AWS CLI**, **`kubectl`**, and **`kops`**, then configure credentials:

```bash
# Configure AWS credentials (prefer IAM roles or least-privilege IAM user over root/Admin)
aws configure

# Verify tools
aws --version
kubectl version --client
kops version
```

### Step 2: Create a Versioned, Encrypted S3 State Store
*(Enable **versioning** so accidental edits or cluster state deletions can be rolled back.)*

```bash
export BUCKET_NAME="my-kops-state-store-unique-123"
export AWS_REGION="ap-south-1"
export KOPS_STATE_STORE="s3://${BUCKET_NAME}"

# Create S3 bucket (omit LocationConstraint if using us-east-1)
aws s3api create-bucket \
  --bucket "${BUCKET_NAME}" \
  --region "${AWS_REGION}" \
  --create-bucket-configuration LocationConstraint="${AWS_REGION}"

# Enable versioning (critical best practice!)
aws s3api put-bucket-versioning \
  --bucket "${BUCKET_NAME}" \
  --versioning-configuration Status=Enabled

# Block public access & enforce server-side encryption
aws s3api put-public-access-block \
  --bucket "${BUCKET_NAME}" \
  --public-access-block-configuration BlockPublicAcls=true,IgnorePublicAcls=true,BlockPublicPolicy=true,RestrictPublicBuckets=true
```

### Step 3: DNS Setup (Pick One Option)

**Option A — Dev / Staging (`.k8s.local` gossip DNS, no domain needed):**
```bash
export NAME="devcluster.k8s.local"
```

**Option B — Production (Custom Domain + Route 53 Hosted Zone):**
```bash
export NAME="k8s.example.com"
aws route53 create-hosted-zone \
  --name "${NAME}" \
  --caller-reference "$(date +%s)"
# Remember to point your registrar's NS records (e.g., GoDaddy/Namecheap) to Route 53!
```

### Step 4: Create Cluster Config *(Writes to S3 Only — No EC2 Charges Yet)*

```bash
kops create cluster \
  --name="${NAME}" \
  --state="${KOPS_STATE_STORE}" \
  --zones="${AWS_REGION}a" \
  --node-count=2 \
  --node-size=t3.medium \
  --control-plane-size=t3.medium \
  --control-plane-volume-size=20 \
  --node-volume-size=20
```
*(Production HA tip: pass 3 zones, e.g., `--zones=ap-south-1a,ap-south-1b,ap-south-1c`, with `--control-plane-count=3` so `etcd` maintains a 3-node Raft quorum across Availability Zones.)*

### Step 5: Provision Infrastructure (`--yes` Launches AWS Resources!)

```bash
# Preview changes first without launching anything:
kops update cluster --name="${NAME}" --state="${KOPS_STATE_STORE}"

# Apply changes, launch AWS infrastructure, and export admin kubeconfig:
kops update cluster --name="${NAME}" --state="${KOPS_STATE_STORE}" --yes --admin
```

### Step 6: Validate, Edit, Upgrade & Manage Multiple Clusters

```bash
# Wait ~5-10 minutes, then validate cluster health:
kops validate cluster --name="${NAME}" --state="${KOPS_STATE_STORE}" --wait 10m

# Edit cluster spec (e.g., Kubernetes version upgrade, add-ons) or worker ASG size:
kops edit cluster --name="${NAME}" --state="${KOPS_STATE_STORE}"
kops edit ig --name="${NAME}" nodes-${AWS_REGION}a --state="${KOPS_STATE_STORE}"

# Apply configuration edits & roll nodes gracefully (one-by-one cordoning/draining):
kops update cluster --name="${NAME}" --state="${KOPS_STATE_STORE}" --yes
kops rolling-update cluster --name="${NAME}" --state="${KOPS_STATE_STORE}" --yes

# List ALL clusters tracked in your S3 state store:
kops get clusters --state="${KOPS_STATE_STORE}"
```

### Step 7: Cleanup (Stop All AWS Billing!)

```bash
# Preview resources slated for deletion
kops delete cluster --name="${NAME}" --state="${KOPS_STATE_STORE}"

# Permanently destroy cluster EC2, ASGs, EBS volumes, VPC, and Load Balancers
kops delete cluster --name="${NAME}" --state="${KOPS_STATE_STORE}" --yes
```

---

## 6. Missing Concepts & Production Pitfalls to Watch Out For

These critical details complete what the introductory demo skipped or glossed over:

1. **Missing IAM Policy (`AmazonRoute53FullAccess` & Least Privilege):**
   * The video listed `EC2FullAccess`, `S3FullAccess`, `IAMFullAccess`, and `VPCFullAccess`—if you use a custom Route 53 domain, **`AmazonRoute53FullAccess`** is *also* required (plus EventBridge/SQS if using spot termination handling).
   * In production, avoid `AdministratorAccess` or static long-lived access keys on laptops; attach a dedicated `kops` IAM group/role following the official `kOps` IAM documentation, or run `kOps` from a CI/CD runner using short-lived IAM/OIDC roles.
2. **Don't Use `t2.micro` for Real Control Plane Nodes:**
   * A `t2.micro` instance has only **1 GB RAM**—`kube-apiserver`, `etcd`, `kube-controller-manager`, `kube-scheduler`, and `kubelet` together often hit memory pressure or OOM crashes. Use at least **`t3.medium` (4 GB RAM)** for stable lab/staging nodes when testing real workloads.
3. **Why S3 Versioning & Encryption Matter:**
   * Without **S3 Versioning**, a bad `kops edit` or overwritten config can make recovery painful. Always enable versioning, public access blocks, and encryption (SSE-S3 or KMS) on the state store bucket.
4. **Always Use `kops rolling-update`, Not Manual Instance Termination:**
   * After editing cluster configs or upgrading Kubernetes minor versions, `kops rolling-update cluster` safely drains Pods off old nodes, replaces instances with updated Launch Templates, and validates cluster health before moving to the next node.
5. **Terraform Integration (`--target=terraform`):**
   * Many DevOps teams prefer GitOps/IaC review workflows instead of letting `kOps` apply AWS API calls directly. `kops update cluster --target=terraform --out=./terraform` generates Terraform files so teams can run `terraform plan` / `apply` in CI!
6. **Gossip (`.k8s.local`) vs. Route 53 DNS in Practice:**
   * `.k8s.local` relies on gossip discovery (no public DNS zone required), which works nicely for single-VPC dev/internal clusters. Production clusters generally use **Route 53** (public or private hosted zones) for reliable API endpoint discovery and cleaner external tooling integration.
7. **Don't Forget `etcd` Backups & Cleanup:**
   * Even though AWS EBS volumes survive EC2 reboots, they are *not* backups against accidental deletion or corruption. Production self-managed clusters pair `kOps` with scheduled `etcd` snapshots (or **Velero** for Kubernetes manifests + persistent volumes).
   * And remember Step 7 (`kops delete cluster --yes`)—leaving an idle `kOps` cluster running silently bills EC2, EBS, and Load Balancer hours!

---

## 7. Summary Comparison Table

| Dimension | Local (`minikube` / `kind`) | Self-Managed (`kOps` on EC2) | Enterprise (`OpenShift` / `Rancher`) | Cloud-Managed (`EKS` / `GKE` / `AKS`) |
|---|---|---|---|---|
| **Control Plane Management** | Single local process/container | You manage (HA via ASGs + `etcd`) | Platform tooling + vendor patches | Cloud provider manages & patches |
| **Multi-Cluster Management** | Manual local contexts | Strong via versioned S3 state store | Built-in fleet UI / GitOps | Strong with Terraform / Fleet / Argo CD |
| **DNS / Discovery** | Localhost / loopback | Route 53 or `.k8s.local` gossip | Enterprise DNS / integrated ingress | Cloud-managed API endpoint |
| **Vendor Support SLA** | None | Community only (AWS supports EC2 only) | Commercial subscription SLA | Cloud provider SLA |
| **Ideal Scenario** | Daily learning & local testing | Custom AWS control, learning prod ops | Regulated/hybrid enterprise orgs | Most modern cloud production teams |

---

## 8. Quick Glossary for Fast Revision

| Term | Plain-Language Meaning |
|---|---|
| **Distribution** | Vendor-packaged Kubernetes adding ops UX, security defaults, patching, and support SLAs. |
| **`kOps`** | Open-source CLI automating AWS (and beta/experimental other cloud) Kubernetes cluster lifecycles. |
| **`kubeadm`** | Core upstream tool to bootstrap Kubernetes clusters step by step on Linux servers. |
| **`kubespray`** | Ansible-driven multi-cloud/on-prem Kubernetes deployment framework. |
| **`Cluster API` (`CAPI`)** | Kubernetes-native project managing cluster lifecycles declaratively with CRDs. |
| **S3 State Store** | Versioned Amazon S3 bucket storing every `kOps` cluster's declarative configuration. |
| **`.k8s.local` (Gossip DNS)** | Naming convention allowing `kOps` internal discovery without a Route 53 domain. |
| **Route 53 Hosted Zone** | AWS DNS zone storing records pointing to the cluster's API and internal endpoints. |
| **ASG (Auto Scaling Group)** | AWS group automatically maintaining desired Control Plane / Worker EC2 instance counts. |
| **`kops rolling-update`** | Safely replaces cluster EC2 instances one by one (cordon → drain → terminate → validate). |
| **Least Privilege IAM** | Granting users/tools only the exact AWS permissions needed—never blanket Admin access in prod. |
| **Velero** | Open-source backup/restore tool for Kubernetes cluster resources and persistent volumes. |

---

## 9. Day-03 Interview Questions & Answers

1. **What is the difference between deploying Kubernetes on EC2 (e.g., via `kOps`) vs. using Amazon EKS?**  
   With `kOps` on EC2, you own the Control Plane (`etcd`, API Server, upgrades, HA, snapshots) and AWS supports only the underlying EC2/EBS infrastructure. With **EKS**, AWS manages and patches the Control Plane behind an SLA, while you manage apps, add-ons, and worker node groups/Fargate.
2. **How do you manage dozens or hundreds of self-managed clusters with `kOps`?**  
   Store every cluster's declarative specs in a **versioned, encrypted S3 state store** (`KOPS_STATE_STORE`), use consistent instance group definitions or `--target=terraform` inside Git/CI pipelines, and run `kops update cluster` / `kops rolling-update cluster` for safe, repeatable changes.
3. **What is the difference between `kops create cluster` and `kops update cluster --yes`?**  
   `kops create cluster` generates the desired cluster definition inside the **S3 state store** without launching AWS resources. `kops update cluster --yes` reconciles S3 against AWS and actually provisions/modifies EC2 instances, ASGs, VPC resources, EBS volumes, and DNS records.
4. **When do you use `.k8s.local` vs. a Route 53 custom domain with `kOps`?**  
   Use **`.k8s.local`** (gossip DNS) for quick dev/staging clusters when you don't want to buy or manage a custom domain. Use a **Route 53 hosted zone** with a company domain for production clusters requiring standard DNS resolution.
5. **What critical safety/cost steps should accompany any `kOps` deployment?**  
   Enable S3 bucket versioning/encryption/public-access blocks, use least-privilege IAM roles (including Route 53 permissions when using DNS), avoid undersized 1 GB instances (`t2.micro`) for Control Plane nodes, schedule `etcd`/Velero backups, and run `kops delete cluster --yes` to remove unused test clusters.

---

## 10. Revision Checklist & Day-04 Preview

- [ ] Can explain why **Minikube / kind / k3d** are for local dev, not production SLAs.
- [ ] Understand what a **Kubernetes distribution** is (and why Docker Swarm is *not* one).
- [ ] Can contrast **`kubeadm`**, **`kubespray`**, **`kOps`**, **`Terraform + EKS`**, and **OpenShift / Rancher**.
- [ ] Know the full **`kOps` lifecycle** (`create` → `update --yes --admin` → `validate` → `edit` + `rolling-update` → `delete --yes`).
- [ ] Remember the **missing production practices**: S3 versioning, Route 53 IAM policy, `t3.medium` minimum sizing, `--target=terraform`, and `etcd`/Velero backups.

### Next Up (Day 04 Preview)
* Setting up **Minikube** locally (zero AWS cost) + **Kubernetes Pods** deep dive (YAML anatomy, multi-container/sidecar Pods, lifecycle phases, and `kubectl` debugging commands)

---

### TL;DR

* Local tools (**Minikube**, **kind**, **k3d**, **MicroK8s**) are strictly for dev/learning; production teams use HA distributions (**OpenShift**, **Rancher**, **Tanzu**), **cloud-managed K8s** (**EKS/GKE/AKS**), or lifecycle tools like **`kOps`**.
* **`kOps`** automates self-managed AWS clusters using a centralized **S3 state store** (enable versioning + encryption!), ASGs, EBS volumes, and IAM roles.
* **`kops create cluster`** writes config to S3 only; **`kops update cluster --yes --admin`** launches AWS infra; **`kops rolling-update`** upgrades nodes safely; **`kops delete cluster --yes`** stops billing.
* Use **`.k8s.local`** gossip DNS for dev/testing without custom domains, and a **Route 53 hosted zone** (don't forget `AmazonRoute53FullAccess`!) for production.
* Size Control Plane nodes at **`t3.medium`+** rather than `t2.micro`, and keep routine labs on **Minikube** to avoid surprise AWS charges.
