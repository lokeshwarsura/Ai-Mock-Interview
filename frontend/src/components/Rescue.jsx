import { Component } from 'react'

/** Shows a way out instead of an empty page when a page breaks, for example because the site was updated while it was open. */
export default class Rescue extends Component {
  state = { broken: false }

  static getDerivedStateFromError() {
    return { broken: true }
  }

  render() {
    if (!this.state.broken) return this.props.children
    return (
      <main className="waiting">
        <h1>This page stopped working</h1>
        <p>Every answer you have sent is saved. Reload the page to go on.</p>
        <div className="actions">
          <button type="button" className="button" onClick={() => window.location.reload()}>
            Reload the page
          </button>
          <a href="/" className="button-plain">
            Go to the start page
          </a>
        </div>
      </main>
    )
  }
}
