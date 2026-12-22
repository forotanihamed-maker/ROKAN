allprojects {
    repositories {
        google()
        mavenCentral()
    }
}

val output = rootProject.layout.buildDirectory.dir("../../build").get()
rootProject.layout.buildDirectory.value(output)

subprojects {
    project.layout.buildDirectory.value(output.dir(project.name))
    project.evaluationDependsOn(":app")
}

tasks.register<Delete>("clean") {
    delete(rootProject.layout.buildDirectory)
}
