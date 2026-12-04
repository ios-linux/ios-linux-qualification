// swift-tools-version: 6.0
import PackageDescription

let package = Package(
    name: "QualificationLogic",
    platforms: [.iOS(.v17)],
    products: [.library(name: "QualificationLogic", targets: ["QualificationLogic"])],
    targets: [
        .target(name: "QualificationLogic"),
        .testTarget(name: "QualificationLogicTests", dependencies: ["QualificationLogic"]),
    ]
)
